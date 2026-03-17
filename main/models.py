from django.db import models
from django.contrib.auth.models import AbstractUser

# Create your models here.
class Region(models.Model):
    name = models.CharField(max_length=255)
    
    class Meta:
        verbose_name_plural = "Regions"
    
    def __str__(self):
        return self.name


class City(models.Model):
    name = models.CharField(max_length=255)
    region = models.ForeignKey(Region, on_delete=models.CASCADE, related_name='cities')
    
    class Meta:
        verbose_name_plural = "Cities"
    
    def __str__(self):
        return f"{self.name} - {self.region.name}"


class University(models.Model):
    name = models.CharField(max_length=255)
    city = models.CharField(max_length=100, blank=True, null=True)
    
    class Meta:
        verbose_name_plural = "Universities"
    
    def __str__(self):
        return self.name


class Faculty(models.Model):
    name = models.CharField(max_length=255)
    university = models.ForeignKey(University, on_delete=models.CASCADE, related_name='faculties')
    
    class Meta:
        verbose_name_plural = "Faculties"
    
    def __str__(self):
        return f"{self.name} - {self.university.name}"


class DocumentType(models.Model):
    """
    Document type categories for applications
    Kategoriyalar: Kambagal, Mahalla, Hokimiyat, Nogironlik, Yetim, Akademik, Boshqa
    """
    CATEGORY_CHOICES = [
        ('poverty', 'Kambagatlik Malumotnomasi'),
        ('mahalla', 'Mahalla Malumotnomasi'),
        ('hokimiyat', 'Tuman Hokimligi Malumotnomasi'),
        ('widow', 'Ayolllar Ro\'yxati'),
        ('disability', 'Nogironlik Guvohnomasi'),
        ('orphan', 'Yetim Guvohnomasi'),
        ('academic', 'Akademik Sertifikat'),
        ('other', 'Boshqa Hujjatlar'),
    ]
    
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        unique=True
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    icon = models.CharField(max_length=10, default='📄')  # Emoji or icon code
    required = models.BooleanField(default=False)
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order']
        verbose_name_plural = "Document Types"
    
    def __str__(self):
        return self.name


class User(AbstractUser):
    ROLE_CHOICES = [
        ('student', 'Student'),
        ('sponsor', 'Sponsor'),
    ]
    
    STUDENT_TYPE_CHOICES = [
        ('bachelor', 'Bachelor'),
        ('magistrature', 'Magistrature'),
    ]
    
    COURSE_CHOICES = [
        (1, '1st Year'),
        (2, '2nd Year'),
        (3, '3rd Year'),
        (4, '4th Year'),
        (5, '5th Year'),
        (6, '6th Year'),
    ]
    
    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='student'
    )
    phone_number = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )
    profile_image = models.ImageField(
        upload_to='profile_images/',
        blank=True,
        null=True
    )
    
    # Student specific fields
    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        blank=True,
        null=True
    )
    city = models.ForeignKey(
        City,
        on_delete=models.SET_NULL,
        blank=True,
        null=True
    )
    university = models.ForeignKey(
        University,
        on_delete=models.SET_NULL,
        blank=True,
        null=True
    )
    student_type = models.CharField(
        max_length=20,
        choices=STUDENT_TYPE_CHOICES,
        blank=True,
        null=True
    )
    course = models.IntegerField(
        choices=COURSE_CHOICES,
        blank=True,
        null=True
    )
    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.SET_NULL,
        blank=True,
        null=True
    )
    contract_summa = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True
    )
    contract_file = models.FileField(
        upload_to='contract_files/',
        blank=True,
        null=True
    )
    reference_file = models.FileField(
        upload_to='reference_files/',
        blank=True,
        null=True
    )
    
    # Sponsor specific fields
    project_transaction_card = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        default=0,
        help_text="Total money available for sponsoring"
    )
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"



class Application(models.Model):
    """
    Talabaning arizasi - bir marta yaratiladi
    """
    STATUS_CHOICES = [
        ('checking', 'Tekshirilmoqda'),
        ('approved', 'Tasdiqlangan'),
        ('rejected', 'Rad etilgan'),
    ]
    
    student = models.ForeignKey(
        'User',
        on_delete=models.CASCADE,
        related_name='applications',
        limit_choices_to={'role': 'student'}
    )
    university = models.ForeignKey(
        'University',
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    contract_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Kontrakt summasi"
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Ariza tavsifi"
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='checking'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Ariza"
        verbose_name_plural = "Arizalar"
    
    def get_total_paid(self):
        """Umumiy to'langan summa"""
        return self.payments.filter(status='accepted').aggregate(
            models.Sum('amount')
        )['amount__sum'] or 0
    
    def get_remaining_amount(self):
        """Qolgan summa"""
        return self.contract_amount - self.get_total_paid()
    
    def __str__(self):
        return f"{self.student.username} - {self.contract_amount} so'm ({self.get_status_display()})"


class ApplicationDocument(models.Model):
    """
    Application ga tegishli hujjatlar
    Har bir ariza ko'p hujjatlarga ega bo'lishi mumkin
    """
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='documents'
    )
    document_type = models.ForeignKey(
        DocumentType,
        on_delete=models.SET_NULL,
        null=True
    )
    file = models.FileField(
        upload_to='application_documents/%Y/%m/%d/',
        help_text="Hujjat fayli (.pdf, .docx, .doc)"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = "Application Document"
        verbose_name_plural = "Application Documents"
    
    def __str__(self):
        return f"{self.application.id} - {self.document_type.name}"


class Payment(models.Model):
    """
    Sponsor tomonidan to'lov - bir arizaga ko'p to'lov bo'lishi mumkin
    """
    STATUS_CHOICES = [
        ('pending', 'Kutilmoqda'),
        ('accepted', 'Qabul qilindi'),
        ('rejected', 'Rad etildi'),
    ]
    
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name='payments'
    )
    sponsor = models.ForeignKey(
        'User',
        on_delete=models.CASCADE,
        related_name='sponsor_payments',
        limit_choices_to={'role': 'sponsor'}
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="To'lov summasi"
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "To'lov"
        verbose_name_plural = "To'lovlar"
    
    def save(self, *args, **kwargs):
        # Validation: amount should not exceed remaining amount
        if not self.pk:  # New payment
            remaining = self.application.get_remaining_amount()
            if self.amount > remaining:
                raise ValueError(
                    f"To'lov summasi ({self.amount}) qolgan summadan ({remaining}) ortiq bo'lmasligi kerak!"
                )
        
        # If status changes to accepted
        if self.pk:
            old_payment = Payment.objects.get(pk=self.pk)
            if old_payment.status != 'accepted' and self.status == 'accepted':
                # Update sponsor balance
                self.sponsor.project_transaction_card -= self.amount
                self.sponsor.save()
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.sponsor.username} → {self.application.student.username} - {self.amount} so'm"