import uuid
from django.db import models
from django.core.validators import MinValueValidator,MaxValueValidator
from django.core.exceptions import ValidationError
BODY_LABELS={'Sedan':'Седан','Hatchback':'Хэтчбек','Crossover':'Кроссовер','SUV':'Внедорожник','Pickup':'Пикап','Minivan':'Минивэн','Station Wagon':'Универсал','Liftback':'Лифтбек'}
BODY_SLUGS={'Sedan':'sedan','Hatchback':'hatchback','Crossover':'crossover','SUV':'suv','Pickup':'pickup','Minivan':'minivan','Station Wagon':'wagon','Liftback':'liftback'}
class Car(models.Model):
    class CatalogState(models.TextChoices):
        MANUAL = 'manual', 'Добавлена вручную'
        LISTED = 'listed', 'В каталоге CLIPS'
        REMOVED = 'removed', 'Убрана из каталога CLIPS'

    code=models.SlugField(unique=True)
    name=models.CharField('Модель',max_length=120)
    generation=models.CharField('Поколение / модификация',max_length=150,blank=True)
    body=models.CharField('Тип кузова',max_length=30,choices=list(BODY_LABELS.items()))
    segment=models.CharField('Группа каталога',max_length=10,choices=[('budget','Бюджетная'),('mid','Средняя'),('high','Высокая')])
    new_price=models.PositiveIntegerField('Ориентир цены нового, ₽',null=True,blank=True,validators=[MinValueValidator(1)])
    used_price=models.PositiveIntegerField('Ориентир цены подержанного, ₽',null=True,blank=True,validators=[MinValueValidator(1)])
    seats=models.PositiveSmallIntegerField('Число мест с водителем',null=True,blank=True,validators=[MinValueValidator(1),MaxValueValidator(9)])
    rear_sliding_doors=models.BooleanField('Подтверждены задние сдвижные двери',default=False)
    used_age=models.PositiveSmallIntegerField('Возраст рассматриваемого подержанного, лет',null=True,blank=True,validators=[MaxValueValidator(80)])
    transmission=models.CharField('Коробка',max_length=4,choices=[('MT','Механика'),('AT','Без ручного переключения'),('BOTH','Есть разные варианты')])
    model_weight=models.FloatField('Вес модели',default=0.8,validators=[MinValueValidator(0.0),MaxValueValidator(1.0)])
    source=models.TextField('Источники / обоснование',blank=True)
    price_date=models.DateField('Дата оценки стоимости',null=True,blank=True)
    is_demo=models.BooleanField('Учебные непроверенные данные',default=True)
    active=models.BooleanField('Участвует в подборе',default=True)
    catalog_state = models.CharField(max_length=7, choices=CatalogState.choices, default=CatalogState.MANUAL, editable=False)
    class Meta: ordering=['body','name','code'];verbose_name='Автомобиль';verbose_name_plural='Автомобили'
    def __str__(self): return f'{self.name} {self.generation}'.strip()
    @property
    def rule_group(self): return f'model_{BODY_SLUGS[self.body]}_{self.segment}'
    def clean(self):
        if not self.new_price and not self.used_price: raise ValidationError('Укажите хотя бы один ориентир цены.')
        if not self.is_demo and (not self.seats or not self.generation or not self.source or not self.price_date):
            raise ValidationError('Для проверенной записи нужны места, поколение/модификация, источник и дата оценки цены.')

class Consultation(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    session_key=models.CharField(max_length=40,db_index=True)
    answers=models.JSONField()
    result=models.JSONField()
    knowledge_version=models.CharField(max_length=64)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['-created_at'];verbose_name='Консультация';verbose_name_plural='Консультации'
