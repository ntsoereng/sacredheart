import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('vacancies', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='vacancy',
            name='number_of_posts',
            field=models.PositiveIntegerField(default=1, help_text='Enter at least 1.', validators=[django.core.validators.MinValueValidator(1)]),
        ),
    ]
