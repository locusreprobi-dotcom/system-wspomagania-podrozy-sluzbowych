from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='CountryAllowance',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('country_name', models.CharField(max_length=100, unique=True)),
                ('currency', models.CharField(max_length=3)),
                ('daily_allowance', models.DecimalField(decimal_places=2, max_digits=12)),
                ('lodging_limit', models.DecimalField(decimal_places=2, max_digits=12)),
                ('is_active', models.BooleanField(default=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'stawka diety zagranicznej',
                'verbose_name_plural': 'stawki diet zagranicznych',
                'ordering': ['country_name'],
            },
        ),
        migrations.CreateModel(
            name='NbpRate',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('currency', models.CharField(max_length=3)),
                ('expense_date', models.DateField()),
                ('effective_date', models.DateField()),
                ('table', models.CharField(max_length=1)),
                ('table_number', models.CharField(max_length=32)),
                ('rate', models.DecimalField(decimal_places=6, max_digits=14)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('currency', 'expense_date'), name='unique_nbp_currency_expense_date')],
            },
        ),
    ]
