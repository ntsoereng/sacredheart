from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event

from .models import Vacancy


def vacancy_data(**overrides):
    data = {
        "job_title": "English Teacher",
        "department": "Languages Department",
        "employment_type": "full_time",
        "location": "Sacred Heart High School",
        "application_deadline": timezone.localdate() + timedelta(days=14),
        "status": "open",
        "job_description": "<p>Teach English.</p>",
        "minimum_qualifications": "<ul><li>Teaching qualification</li></ul>",
        "experience_requirements": "<p>Two years preferred.</p>",
        "skills_competencies": "<ul><li>Communication</li></ul>",
        "application_instructions": "<p>Email a CV and certificates.</p>",
        "contact_email": "careers@sacredheart.ac.ls",
        "is_published": True,
    }
    data.update(overrides)
    return data


class PublicVacancyTests(TestCase):
    def test_only_open_published_unexpired_vacancies_are_visible(self):
        visible = Vacancy.objects.create(**vacancy_data(application_deadline=timezone.localdate()))
        Vacancy.objects.create(**vacancy_data(job_title="Draft Role", is_published=False))
        Vacancy.objects.create(**vacancy_data(job_title="Filled Role", status="filled"))
        Vacancy.objects.create(**vacancy_data(job_title="Closed Role", status="closed"))
        Vacancy.objects.create(**vacancy_data(
            job_title="Expired Role",
            application_deadline=timezone.localdate() - timedelta(days=1),
        ))

        for page in ("vacancy-list", "home"):
            with self.subTest(page=page):
                response = self.client.get(reverse(page))
                self.assertContains(response, visible.job_title)
                self.assertContains(response, ">1 post</span>")
                self.assertNotContains(response, "Draft Role")
                self.assertNotContains(response, "Filled Role")
                self.assertNotContains(response, "Closed Role")
                self.assertNotContains(response, "Expired Role")

    def test_post_counts_appear_on_the_list_home_and_detail(self):
        vacancy = Vacancy.objects.create(**vacancy_data(number_of_posts=3))

        for page in ("vacancy-list", "home"):
            with self.subTest(page=page):
                self.assertContains(self.client.get(reverse(page)), "3 posts")

        detail = self.client.get(reverse("vacancy-detail", args=[vacancy.slug]))
        self.assertContains(detail, "Number of posts")
        self.assertContains(detail, ">3</dd>")

    def test_public_vacancies_omit_employment_type_and_location(self):
        vacancy = Vacancy.objects.create(**vacancy_data(
            employment_type="part_time",
            location="Recruitment campus annex",
        ))
        urls = (
            reverse("vacancy-list"),
            reverse("home"),
            reverse("vacancy-detail", args=[vacancy.slug]),
        )

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, vacancy.job_title)
                self.assertNotContains(response, vacancy.get_employment_type_display())
                self.assertNotContains(response, vacancy.location)

    def test_list_and_search_preview_the_job_description(self):
        vacancy = Vacancy.objects.create(**vacancy_data(
            short_summary="Earlier vacancy summary.",
            job_description="<p>Teach&nbsp;English.</p><p>Lead the reading programme.</p>",
        ))

        responses = (
            self.client.get(reverse("vacancy-list")),
            self.client.get(reverse("search"), {"q": "reading programme"}),
        )
        for response in responses:
            self.assertContains(response, vacancy.job_title)
            self.assertContains(response, "Teach English. Lead the reading programme.")
            self.assertNotContains(response, vacancy.short_summary)

        detail = self.client.get(reverse("vacancy-detail", args=[vacancy.slug]))
        self.assertNotContains(detail, vacancy.short_summary)

    def test_detail_omits_additional_requirements_with_no_visible_text(self):
        vacancy = Vacancy.objects.create(**vacancy_data())
        detail_url = reverse("vacancy-detail", args=[vacancy.slug])

        for content in ("", "<p></p>", "<div><br></div>", "<p>&nbsp;\u200b</p>"):
            with self.subTest(content=content):
                Vacancy.objects.filter(pk=vacancy.pk).update(additional_requirements=content)
                self.assertNotContains(self.client.get(detail_url), "Additional requirements")

    def test_detail_shows_additional_requirements_with_text(self):
        vacancy = Vacancy.objects.create(**vacancy_data(
            additional_requirements="<p>Provide a current police clearance.</p>",
        ))

        response = self.client.get(reverse("vacancy-detail", args=[vacancy.slug]))

        self.assertContains(response, "Additional requirements")
        self.assertContains(response, vacancy.additional_requirements, html=True)

    def test_home_vacancies_follow_the_featured_event(self):
        Event.objects.create(
            title="Featured school event",
            description="An upcoming school event.",
            event_date=timezone.localdate(),
            featured=True,
        )
        vacancy = Vacancy.objects.create(**vacancy_data())
        detail_url = reverse("vacancy-detail", args=[vacancy.slug])

        response = self.client.get(reverse("home"))
        self.assertContains(response, f'href="{detail_url}"')
        self.assertLess(
            response.content.index(b'id="featured-event-title"'),
            response.content.index(b'id="home-vacancies-heading"'),
        )

    def test_home_vacancies_are_hidden_when_none_are_open(self):
        Vacancy.objects.create(**vacancy_data(status="closed"))

        response = self.client.get(reverse("home"))
        self.assertNotContains(response, 'id="home-vacancies-heading"')

    def test_expired_vacancy_detail_is_not_public(self):
        vacancy = Vacancy.objects.create(**vacancy_data(
            application_deadline=timezone.localdate() - timedelta(days=1),
        ))
        response = self.client.get(reverse("vacancy-detail", args=[vacancy.slug]))
        self.assertEqual(response.status_code, 404)


class StaffVacancyTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="recruiter", password="test-password", is_staff=True
        )
        self.user.user_permissions.add(
            Permission.objects.get(codename="view_vacancy"),
            Permission.objects.get(codename="add_vacancy"),
            Permission.objects.get(codename="change_vacancy"),
        )
        self.client.force_login(self.user)

    def test_authorised_staff_can_create_a_vacancy(self):
        create_url = reverse("vacancy-create")
        self.assertNotContains(self.client.get(create_url), 'name="short_summary"')
        data = vacancy_data(
            application_deadline=(timezone.localdate() + timedelta(days=14)).isoformat(),
            job_description="<p>Teach.</p><script>alert(1)</script>",
            number_of_posts=2,
        )
        response = self.client.post(create_url, data)

        self.assertRedirects(response, reverse("content-manager"))
        vacancy = Vacancy.objects.get()
        self.assertEqual(vacancy.created_by, self.user)
        self.assertEqual(vacancy.number_of_posts, 2)
        self.assertNotIn("<script", vacancy.job_description)
        self.assertEqual(vacancy.contact_email, "careers@sacredheart.ac.ls")

    def test_editing_a_vacancy_requires_at_least_one_post(self):
        vacancy = Vacancy.objects.create(**vacancy_data())
        edit_url = reverse("vacancy-edit", args=[vacancy.pk])
        data = vacancy_data(application_deadline=vacancy.application_deadline.isoformat())

        response = self.client.post(edit_url, {**data, "number_of_posts": 0})
        self.assertContains(response, "Ensure this value is greater than or equal to 1.")
        vacancy.refresh_from_db()
        self.assertEqual(vacancy.number_of_posts, 1)

        response = self.client.post(edit_url, {**data, "number_of_posts": 4})
        self.assertRedirects(response, reverse("content-manager"))
        vacancy.refresh_from_db()
        self.assertEqual(vacancy.number_of_posts, 4)

    def test_staff_without_vacancy_permission_is_forbidden(self):
        user = get_user_model().objects.create_user(
            username="restricted-vacancy-user", password="test-password", is_staff=True
        )
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("vacancy-create")).status_code, 403)
