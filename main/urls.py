"""
URL Configuration - No Changes Needed

This file remains the same. The CreateApplicationView uses the existing route
and all functionality is handled internally in the view.
"""

from django.urls import path
from . import views

app_name = 'main'

urlpatterns = [
    # Dashboard
    path('', views.DashboardView.as_view(), name='dashboard'),
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    
    # Auth
    path('login/', views.UserLoginView.as_view(), name='login'),
    path('logout/', views.UserLogoutView.as_view(), name='logout'),
    path('register/', views.UserRegisterView.as_view(), name='register'),
    
    # Student - Applications
    path('my-applications/', views.MyApplicationListView.as_view(), name='my_applications'),
    path('create-application/', views.CreateApplicationView.as_view(), name='create_application'),
    
    # Sponsor - View approved applications (students)
    path('students/', views.StudentListView.as_view(), name='student_list'),
    path('payment/create/<int:application_id>/', views.CreatePaymentView.as_view(), name='create_payment'),
    path('payments/', views.PaymentListView.as_view(), name='payment_list'),
    
    # Admin - Manage applications and payments
    path('manage/applications/', views.ApplicationListView.as_view(), name='application_list'),
    path('manage/application/<int:application_id>/status/', views.UpdateApplicationStatusView.as_view(), name='update_application_status'),
    path('manage/payments/', views.AdminPaymentListView.as_view(), name='admin_payment_list'),
    path('manage/payment/<int:payment_id>/status/', views.UpdatePaymentStatusView.as_view(), name='update_payment_status'),
      path(
        'topup-balance/',
        views.TopupBalanceView.as_view(),
        name='topup_balance'
    ),
       
    # ========== STUDENT PROFILE PATHS ==========
    path('profile/update/', views.UpdateStudentProfileView.as_view(), name='update_student_profile'),
    
    # AJAX endpoints
    path('api/universities/', views.GetUniversitiesView.as_view(), name='get_universities'),
    path('api/regions/', views.GetRegionsView.as_view(), name='get_regions'),
    path('api/cities/<int:region_id>/', views.GetCitiesByRegionView.as_view(), name='get_cities'),
    path('api/faculties/<int:university_id>/', views.GetFacultiesByUniversityView.as_view(), name='get_faculties'),
    
]