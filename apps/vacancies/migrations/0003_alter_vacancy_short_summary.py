from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('vacancies', '0002_vacancy_number_of_posts'),
    ]

    operations = [
        migrations.AlterField(
            model_name='vacancy',
            name='short_summary',
            field=models.TextField(blank=True, editable=False),
        ),
    ]
