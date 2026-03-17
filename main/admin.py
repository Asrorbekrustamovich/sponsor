from django.contrib import admin

from .models import (
    Region, City, University, Faculty, User,
    DocumentType, Application, ApplicationDocument, Payment
)
from .forms import UserCreationForm, UserChangeForm


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ['name', 'region']
    search_fields = ['name', 'region__name']
    list_filter = ['region']


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    list_display = ['name', 'city']
    search_fields = ['name']


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ['name', 'university']
    search_fields = ['name', 'university__name']
    list_filter = ['university']



@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    add_form = UserCreationForm
    form = UserChangeForm
    model = User
    list_display = ['username', 'email', 'role', 'first_name', 'last_name']
    list_filter = ['role', 'is_staff', 'is_active']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    fieldsets = (
        ('Authentication', {
            'fields': ('username', 'password', 'email')
        }),
        ('Personal Info', {
            'fields': ('first_name', 'last_name', 'phone_number', 'profile_image')
        }),
        ('Student Fields', {
            'fields': ('university', 'faculty', 'student_type', 'course', 'region', 'city'),
            'classes': ('collapse',)
        }),
        ('Sponsor Fields', {
            'fields': ('project_transaction_card',),
            'classes': ('collapse',)
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        ('Important Dates', {
            'fields': ('last_login', 'date_joined')
        }),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'role', 'first_name', 'last_name', 'password1', 'password2'),
        }),
    )


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'required', 'order']
    list_editable = ['required', 'order']
    list_filter = ['required', 'category']
    search_fields = ['name', 'category']
    ordering = ['order']
    
    fieldsets = (
        ('Document Info', {
            'fields': ('category', 'name', 'description', 'icon')
        }),
        ('Settings', {
            'fields': ('required', 'order')
        }),
    )


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ['id', 'student', 'university', 'contract_amount', 'status', 'created_at']
    list_filter = ['status', 'university', 'created_at']
    search_fields = ['student__username', 'student__first_name', 'student__last_name']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Application Info', {
            'fields': ('student', 'university', 'contract_amount', 'description')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:  # Editing an existing object
            return self.readonly_fields + ['student', 'contract_amount']
        return self.readonly_fields


class ApplicationDocumentInline(admin.TabularInline):
    model = ApplicationDocument
    readonly_fields = ['uploaded_at']
    extra = 0


@admin.register(ApplicationDocument)
class ApplicationDocumentAdmin(admin.ModelAdmin):
    list_display = ['application', 'document_type', 'uploaded_at']
    list_filter = ['document_type', 'uploaded_at']
    search_fields = ['application__student__username', 'document_type__name']
    readonly_fields = ['uploaded_at']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'sponsor', 'application', 'amount', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['sponsor__username', 'application__student__username']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Payment Info', {
            'fields': ('application', 'sponsor', 'amount', 'status')
        }),
        ('Dates', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:  # Editing an existing object
            return self.readonly_fields + ['application', 'sponsor', 'amount']
        return self.readonly_fields