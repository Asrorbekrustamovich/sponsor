"""
Complete Views Implementation for Education Finance Management System

FINAL CORRECTED VERSION - PENDING STATUS ONLY:
✓ GET method: sponsor_pending_payments = filter(status='pending')
✓ POST method: sponsor_pending_payments = filter(status='pending')
✓ available_balance NEVER negative
✓ max_donation NEVER negative
"""

import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction as db_transaction
from django.shortcuts import redirect, render, get_object_or_404
from django.views.generic import View, ListView
from django.db.models import Sum, Q
from django.urls import reverse
from django.http import JsonResponse
from django.middleware.csrf import get_token

from .models import User, Application, Payment, University, Faculty, Region, City, DocumentType, ApplicationDocument

logger = logging.getLogger("main.views")


# ============================================================================
# DASHBOARD & AUTHENTICATION VIEWS
# ============================================================================

class DashboardView(LoginRequiredMixin, View):
    """Dashboard - Role-based user redirection"""
    login_url = "main:login"
    
    def get(self, request, *args, **kwargs):
        user = request.user
        
        if user.is_staff:
            return redirect('main:application_list')
        elif user.role == 'student':
            return redirect('main:my_applications')
        elif user.role == 'sponsor':
            return redirect('main:student_list')
        else:
            return redirect('main:my_applications')


class UserLogoutView(View):
    """User Logout View"""
    def get(self, request):
        from django.contrib.auth import logout
        logout(request)
        messages.success(request, "✅ Tizimdan muvaffaqiyatli chiqdingiz!")
        return redirect('main:login')
    
    def post(self, request):
        from django.contrib.auth import logout
        logout(request)
        messages.success(request, "✅ Tizimdan muvaffaqiyatli chiqdingiz!")
        return redirect('main:login')


class UserLoginView(LoginView):
    """User Login View"""
    template_name = 'auth/login.html'
    redirect_authenticated_user = True

    def get_success_url(self):
        user = self.request.user
        if user.is_authenticated and user.role == 'student':
            return reverse('main:my_applications')
        elif user.is_authenticated and user.role == 'sponsor':
            return reverse('main:student_list')
        elif user.is_staff:
            return reverse('main:application_list')
        return reverse('main:dashboard')


class UserRegisterView(View):
    """User Registration View"""
    template_name = 'auth/register.html'

    def get(self, request, *args, **kwargs):
        universities = University.objects.all()
        context = {"universities": universities}
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")
        password_confirm = request.POST.get("password_confirm")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        phone_number = request.POST.get("phone_number")
        role = request.POST.get("role")

        # Student-specific fields
        university_id = request.POST.get("university")
        student_type = request.POST.get("student_type")
        course = request.POST.get("course")
        faculty_id = request.POST.get("faculty")

        errors = []
        if not all([username, email, password, password_confirm, role]):
            errors.append("❌ Barcha maydonlarni to'ldiring!")

        if password != password_confirm:
            errors.append("❌ Parollar mos kelmadi!")

        if User.objects.filter(username=username).exists():
            errors.append("❌ Bu foydalanuvchi nomi allaqachon mavjud!")

        if User.objects.filter(email=email).exists():
            errors.append("❌ Bu email allaqachon ro'yxatdan o'tgan!")

        if role == 'student':
            if not university_id:
                errors.append("❌ Universitet tanlanishi shart!")
            if not student_type:
                errors.append("❌ O'qish turi tanlanishi shart!")
            if not course:
                errors.append("❌ Kurs tanlanishi shart!")
            if not faculty_id:
                errors.append("❌ Fakultet tanlanishi shart!")

        if errors:
            for err in errors:
                messages.error(request, err)
            return redirect("main:register")

        from django.db import transaction
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    phone_number=phone_number,
                    role=role
                )

                if role == 'student':
                    # Convert to correct types and assign as FK, not as string
                    try:
                        user.university = University.objects.get(pk=int(university_id))
                    except Exception:
                        user.university = None
                    user.student_type = student_type
                    try:
                        user.course = int(course)
                    except Exception:
                        user.course = None
                    try:
                        user.faculty = Faculty.objects.get(pk=int(faculty_id))
                    except Exception:
                        user.faculty = None
                    user.save()

                elif role == 'sponsor':
                    user.project_transaction_card = Decimal('0')
                    user.save()
                    messages.info(
                        request, 
                        "💡 Hisobingizni sidebar'dagi 'Hisobni to'ldirish' tugmasi orqali to'ldirishingiz mumkin."
                    )

                messages.success(
                    request, 
                    f"✅ Xush kelibsiz, {username}! Tizimga kirdingiz."
                )
                logger.info(f"New user registered: {username}, role: {role}")
                from django.contrib.auth import login as auth_login
                auth_login(request, user)
                if role == 'student':
                    return redirect('main:my_applications')
                elif role == 'sponsor':
                    return redirect('main:student_list')
                return redirect('main:dashboard')

        except Exception as e:
            logger.exception(f"Registration error: {e}")
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")
            return redirect("main:register")

# ============================================================================
# APPLICATION VIEWS
# ============================================================================

class CreateApplicationView(LoginRequiredMixin, View):
    """Create Application View with Document Upload"""
    template_name = "student/create_application.html"
    login_url = "main:login"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, "Iltimos, avval tizimga kiring!")
            return redirect(self.login_url)
        
        if request.user.is_staff:
            return redirect("main:application_list")
        
        if request.user.role != 'student':
            messages.error(request, "❌ Faqat talaba foydalanuvchilari ariza yuborishi mumkin!")
            return redirect("main:student_list")
            
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        context = self.get_default_context()
        context['document_types'] = DocumentType.objects.all().order_by('order')
        context['student_university'] = request.user.university
        context['student_faculty'] = request.user.faculty
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        # University comes from student's profile, not from form
        student = request.user
        if not student.university:
            messages.error(request, "❌ Profilingizda universitet ko'rsatilmagan! Avval profilingizni to'ldiring.")
            return redirect(reverse("main:my_applications"))

        form_data = {
            'contract_amount': request.POST.get("contract_amount", "").strip(),
            'description': request.POST.get("description", "").strip(),
        }

        errors, validated_data = self.validate_form_data(form_data)

        if errors:
            for err in errors:
                messages.error(request, err)
            context = self.get_default_context()
            context.update(form_data)
            context['document_types'] = DocumentType.objects.all().order_by('order')
            context['student_university'] = student.university
            context['student_faculty'] = student.faculty
            return render(request, self.template_name, context)

        try:
            with db_transaction.atomic():
                application = Application.objects.create(
                    student=student,
                    university=student.university,
                    contract_amount=validated_data['contract_amount'],
                    description=validated_data['description'],
                    status='checking',
                )

                doc_errors = self.process_documents(request, application)

                if doc_errors:
                    for err in doc_errors:
                        messages.warning(request, err)

                messages.success(request, "✅ Arizangiz muvaffaqiyatli yuborildi! Admin tekshiruvidan so'ng natijalarni ko'rishingiz mumkin.")
                return redirect(reverse("main:my_applications"))

        except Exception as e:
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")
            logger.exception(f"CreateApplicationView error: {e}")
            context = self.get_default_context()
            context.update(form_data)
            context['document_types'] = DocumentType.objects.all().order_by('order')
            context['student_university'] = student.university
            context['student_faculty'] = student.faculty
            return render(request, self.template_name, context)

    def get_default_context(self):
        return {
            'university': '',
            'contract_amount': '',
            'description': '',
        }

    def validate_form_data(self, form_data):
        errors = []
        validated_data = {}

        if not form_data['contract_amount']:
            errors.append("❌ Kontrakt summasi kiritilishi shart!")
        else:
            try:
                amount_str = form_data['contract_amount'].replace(' ', '')
                amount = Decimal(amount_str)
                if amount <= 0:
                    errors.append("❌ Kontrakt summasi 0 dan katta bo'lishi kerak!")
                elif amount > 100000000:
                    errors.append("❌ Kontrakt summasi juda katta!")
                else:
                    validated_data['contract_amount'] = amount
            except (InvalidOperation, ValueError):
                errors.append("❌ Kontrakt summasi noto'g'ri formatda!")
        
        validated_data['description'] = form_data['description']
        
        return errors, validated_data

    def process_documents(self, request, application):
        warnings = []
        ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}
        MAX_FILE_SIZE = 10 * 1024 * 1024
        
        document_types = DocumentType.objects.all()
        
        for doc_type in document_types:
            files = request.FILES.getlist(f'doc_{doc_type.category}')
            
            for file in files:
                try:
                    ext = file.name.rsplit('.', 1)[-1].lower()
                    if ext not in ALLOWED_EXTENSIONS:
                        warnings.append(
                            f"⚠️ {doc_type.name}: Noto'g'ri fayl turi (.{ext}). "
                            f"Faqat .pdf, .docx, .doc fayl tipi qabul qilinadi."
                        )
                        continue
                    
                    if file.size > MAX_FILE_SIZE:
                        warnings.append(
                            f"⚠️ {doc_type.name}: Fayl juda katta ({file.size / 1024 / 1024:.1f}MB). "
                            f"Maksimal o'lcham: 10MB"
                        )
                        continue
                    
                    ApplicationDocument.objects.create(
                        application=application,
                        document_type=doc_type,
                        file=file
                    )
                    
                except Exception as e:
                    warnings.append(f"⚠️ {doc_type.name}: Hujjat saqlanishida xatolik: {str(e)}")
                    logger.error(f"Document processing error for {doc_type.name}: {e}")
        
        return warnings


class MyApplicationListView(LoginRequiredMixin, ListView):
    """My Applications List View"""
    model = Application
    template_name = "student/my_applications.html"
    context_object_name = "applications"
    paginate_by = 20

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_staff:
            return redirect("main:application_list")
        
        if request.user.role != 'student':
            messages.error(request, "❌ Faqat talabalar bu sahifani ko'rishi mumkin!")
            return redirect("main:student_list")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return Application.objects.filter(
            student=self.request.user
        ).select_related('university').prefetch_related(
            'payments__sponsor', 'documents__document_type'
        ).order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        applications_with_payments = []
        for app in context['applications']:
            payments = app.payments.filter(status='accepted').select_related('sponsor')
            paid_amount = app.get_total_paid()
            
            app.paid_amount = paid_amount
            app.remaining_amount = app.get_remaining_amount()
            app.payment_list = list(payments)
            applications_with_payments.append(app)
        
        context['applications'] = applications_with_payments
        context["my_applications_active"] = "active"
        context['document_types'] = DocumentType.objects.all().order_by('order')
        
        return context

# ============================================================================
# SPONSOR VIEWS
# ============================================================================

class StudentListView(LoginRequiredMixin, ListView):
    """Student List View for Sponsors"""
    login_url = "main:login"
    model = Application
    template_name = "student/list.html"
    context_object_name = "applications"
    paginate_by = 20

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_staff:
            return redirect("main:application_list")
        
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        applications = Application.objects.filter(
            status='approved'
        ).select_related('student', 'university').annotate(
            total_paid=Sum('payments__amount', filter=Q(payments__status='accepted'))
        ).order_by('-created_at')
        
        applications = [app for app in applications if app.get_remaining_amount() > 0]

        region_id = self.request.GET.get("region")
        if region_id:
            applications = [app for app in applications if app.student.region_id == int(region_id)]

        city_id = self.request.GET.get("city")
        if city_id:
            applications = [app for app in applications if app.student.city_id == int(city_id)]

        university_id = self.request.GET.get("university")
        if university_id:
            applications = [app for app in applications if app.university_id == int(university_id)]

        search = self.request.GET.get("search")
        if search:
            applications = [
                app for app in applications 
                if search.lower() in app.student.first_name.lower() or 
                   search.lower() in app.student.last_name.lower() or 
                   search.lower() in app.student.username.lower()
            ]

        return applications

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        region_id = self.request.GET.get("region")
        city_id = self.request.GET.get("city")

        context["regions"] = Region.objects.all()
        context["universities"] = University.objects.all()
        
        if region_id:
            try:
                selected_region = Region.objects.get(id=region_id)
                context["cities"] = selected_region.cities.all()
                context["selected_region"] = selected_region
            except Region.DoesNotExist:
                context["cities"] = City.objects.none()

        context["selected_city"] = city_id
        context["student_list_active"] = "active"
        
        if self.request.user.role == 'sponsor':
            context["sponsor_balance"] = self.request.user.project_transaction_card
        
        return context


class CreatePaymentView(LoginRequiredMixin, View):
    """
    Create Payment View - FINAL CORRECTED VERSION
    
    KEY LOGIC:
    ============================================================================
    PENDING STATUS ONLY - BOTH GET AND POST METHODS
    
    available_balance = sponsor_balance - sponsor_pending_payments
    
    WHERE:
    sponsor_pending_payments = payments.filter(status='pending') ONLY
    ACCEPTED payments are NOT counted in available_balance calculation
    ============================================================================
    """
    
    login_url = "main:login"
    template_name = "payment/create.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(self.login_url)
        
        if request.user.role != 'sponsor':
            messages.error(request, "❌ Faqat sponsorlar to'lov qilishi mumkin!")
            return redirect("main:student_list")
        
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, application_id, *args, **kwargs):
        """
        GET METHOD - CORRECTED
        ====================================================================
        Calculate sponsor_pending_payments = filter(status='pending') ONLY
        Calculate available_balance = balance - pending_only
        ====================================================================
        """
        application = get_object_or_404(
            Application.objects.select_related('student', 'university'),
            id=application_id,
            status='approved'
        )
        
        # ========== Calculate application remaining ==========
        remaining = application.get_remaining_amount()
        
        # ========== Get sponsor ==========
        sponsor = request.user
        
        # ========== KEY FIX: PENDING STATUS ONLY ==========
        # Count ONLY pending payments (status='pending')
        # ACCEPTED payments are NOT counted in available_balance
        sponsor_pending_payments = sponsor.sponsor_payments.filter(
            status='pending'  # ← ONLY PENDING!
        ).aggregate(Sum('amount'))['amount__sum'] or Decimal('0')
        
        # Get sponsor's total balance
        sponsor_balance = sponsor.project_transaction_card or Decimal('0')
        
        # ========== Calculate how much sponsor can still spend ==========
        # This is: total_balance - already_committed_on_other_apps (PENDING ONLY)
        available_balance = max(
            Decimal('0'),
            sponsor_balance - sponsor_pending_payments
        )
        
        # ========== Calculate maximum payment ==========
        # Maximum sponsor can pay is the MINIMUM of:
        # 1. What the application still needs (remaining)
        # 2. What the sponsor can afford (available_balance)
        max_donation = max(
            Decimal('0'),
            min(remaining, available_balance)
        )
        
        # Build context with all necessary information
        context = {
            "application": application,
            "remaining_amount": remaining,
            "sponsor_balance": sponsor_balance,
            "sponsor_total_committed": sponsor_pending_payments,  # PENDING ONLY
            "available_balance": available_balance,
            "max_donation": max_donation,
            "sponsor": sponsor,
        }
        
        return render(request, self.template_name, context)

    @db_transaction.atomic
    def post(self, request, application_id, *args, **kwargs):
        """
        POST METHOD - CORRECTED
        ====================================================================
        Calculate sponsor_pending_payments = filter(status='pending') ONLY
        Calculate available_balance = balance - pending_only
        ====================================================================
        """
        sponsor = request.user
        
        # Get the application
        application = get_object_or_404(
            Application,
            id=application_id,
            status='approved'
        )
        
        # ========== STEP 1: GET AND PARSE AMOUNT ==========
        amount_str = request.POST.get("amount")

        if not amount_str:
            messages.error(request, "❌ Iltimos, summa kiriting!")
            return redirect("main:create_payment", application_id=application_id)

        try:
            amount_str_cleaned = amount_str.replace(' ', '').replace(',', '.')
            amount = Decimal(amount_str_cleaned)
            
            if amount <= 0:
                messages.error(request, "❌ Summa nol dan katta bo'lishi kerak!")
                return redirect("main:create_payment", application_id=application_id)
                
        except (InvalidOperation, ValueError) as e:
            messages.error(request, "❌ Noto'g'ri summa formati!")
            logger.error(f"Amount parsing error: {e}, input: {amount_str}")
            return redirect("main:create_payment", application_id=application_id)

        try:
            # ========== STEP 2: CALCULATE APPLICATION REMAINING ==========
            remaining = application.get_remaining_amount()
            
            # ========== VALIDATION 1 ==========
            # Check if payment amount doesn't exceed THIS application's remaining amount
            if amount > remaining:
                messages.error(
                    request,
                    f"❌ Talabaning qolgan kontraktiga ({remaining:,.0f} so'm) "
                    f"kiritgan summangiz ortiq! "
                    f"Maksimal to'lov: {remaining:,.0f} so'm"
                )
                logger.warning(
                    f"Payment rejected: amount={amount} exceeds remaining={remaining} "
                    f"for application {application_id}"
                )
                return redirect("main:create_payment", application_id=application_id)

            # ========== STEP 3: CALCULATE SPONSOR BALANCE INFO ==========
            # KEY FIX: PENDING STATUS ONLY
            # Get sponsor's TOTAL committed payments ACROSS ALL APPLICATIONS
            # This includes ONLY pending payments (NOT accepted)
            sponsor_pending_payments = sponsor.sponsor_payments.filter(
                status='pending'  # ← ONLY PENDING!
            ).aggregate(Sum('amount'))['amount__sum'] or Decimal('0')

            # Get sponsor's total balance
            sponsor_balance = sponsor.project_transaction_card or Decimal('0')
            
            # ========== Calculate how much sponsor can still spend ==========
            # This is: total_balance - already_committed_on_other_apps (PENDING ONLY)
            available_balance = max(
                Decimal('0'),
                sponsor_balance - sponsor_pending_payments
            )

            # ========== VALIDATION 2 ==========
            # Check if new payment amount exceeds available balance
            if amount > available_balance:
                messages.error(
                    request,
                    f"❌ Yetarli mablag' yo'q! "
                    f"Kiritgan summangiz: {amount:,.0f} so'm, "
                    f"Mavjud balans: {available_balance:,.0f} so'm"
                )
                logger.warning(
                    f"Payment rejected: amount={amount} exceeds available_balance={available_balance} "
                    f"for sponsor {sponsor.username}"
                )
                return redirect("main:create_payment", application_id=application_id)

            # ========== VALIDATION 3 ==========
            # Double-check: total with new payment won't exceed balance
            total_with_new = sponsor_pending_payments + amount
            if total_with_new > sponsor_balance:
                messages.error(
                    request,
                    f"❌ Hammasi bo'lib {total_with_new:,.0f} so'm bo'ladi, "
                    f"lekin balans: {sponsor_balance:,.0f} so'm. "
                    f"Mavjud balans: {available_balance:,.0f} so'm"
                )
                logger.warning(
                    f"Payment rejected: total_with_new={total_with_new} exceeds balance={sponsor_balance} "
                    f"for sponsor {sponsor.username}"
                )
                return redirect("main:create_payment", application_id=application_id)

            # ========== ALL VALIDATIONS PASSED ==========
            # Create payment record in database
            payment = Payment.objects.create(
                application=application,
                sponsor=sponsor,
                amount=amount,
                status='pending'
            )

            # Calculate new available balance for confirmation message
            new_available = available_balance - amount
            
            # Show success message to user
            messages.success(
                request,
                f"✅ To'lov arizasi yaratildi! "
                f"Talaba: {application.student.get_full_name()}, "
                f"Summa: {amount:,.0f} so'm, "
                f"Qolgan balans: {new_available:,.0f} so'm"
            )

            # Log the successful payment creation
            logger.info(
                f"Payment created successfully: "
                f"payment_id={payment.id}, "
                f"sponsor={sponsor.username} (id={sponsor.id}), "
                f"application_id={application.id}, "
                f"student={application.student.username}, "
                f"amount={amount}, "
                f"sponsor_balance={sponsor_balance}, "
                f"sponsor_pending={sponsor_pending_payments}, "
                f"available_balance={available_balance}, "
                f"status=pending"
            )

            # Redirect to payment list
            return redirect("main:payment_list")

        except Application.DoesNotExist:
            messages.error(request, "❌ Ariza topilmadi!")
            logger.error(f"Application not found: id={application_id}")
            return redirect("main:student_list")
            
        except Exception as e:
            logger.exception(f"CreatePaymentView error: {e}")
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")
            return redirect("main:create_payment", application_id=application_id)


class PaymentListView(LoginRequiredMixin, View):
    """Payment List View"""
    login_url = "main:login"
    template_name = "payment/list.html"

    def get(self, request, *args, **kwargs):
        if request.user.role == 'sponsor':
            payments = request.user.sponsor_payments.select_related(
                'application__student', 'application__university'
            ).order_by('-created_at')
        elif request.user.is_staff:
            payments = Payment.objects.select_related(
                'application__student', 'application__university', 'sponsor'
            ).order_by('-created_at')
        else:
            messages.error(request, "❌ Sizda bu sahifani ko'rish huquqi yo'q!")
            return redirect("main:my_applications")

        total_count = payments.count()
        pending_count = payments.filter(status='pending').count()
        accepted_count = payments.filter(status='accepted').count()
        rejected_count = payments.filter(status='rejected').count()
        total_amount = payments.filter(status='accepted').aggregate(
            Sum('amount')
        )['amount__sum'] or Decimal('0')

        context = {
            "payments": payments,
            "payment_list_active": "active",
            "total_count": total_count,
            "pending_count": pending_count,
            "accepted_count": accepted_count,
            "rejected_count": rejected_count,
            "total_amount": total_amount,
        }
        return render(request, self.template_name, context)


# ============================================================================
# ADMIN VIEWS
# ============================================================================

class ApplicationListView(LoginRequiredMixin, ListView):
    """Application Management View (Admin)"""
    login_url = "main:login"
    model = Application
    template_name = "admin/application_list.html"
    context_object_name = "applications"
    paginate_by = 20

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, "❌ Sizda bu sahifani ko'rish huquqi yo'q!")
            return redirect("main:my_applications")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        queryset = Application.objects.select_related(
            'student', 'university'
        ).prefetch_related('documents__document_type').order_by('-created_at')
        
        status_filter = self.request.GET.get('status')
        if status_filter in ['checking', 'approved', 'rejected']:
            queryset = queryset.filter(status=status_filter)
        
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        all_applications = Application.objects.all()
        context["total_count"] = all_applications.count()
        context["checking_count"] = all_applications.filter(status='checking').count()
        context["approved_count"] = all_applications.filter(status='approved').count()
        context["rejected_count"] = all_applications.filter(status='rejected').count()
        context["status_filter"] = self.request.GET.get('status', '')
        context["application_list_active"] = "active"
        
        return context


class UpdateApplicationStatusView(LoginRequiredMixin, View):
    """Update Application Status View"""
    login_url = "main:login"

    def post(self, request, application_id, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, "❌ Sizda bu amalni bajarish huquqi yo'q!")
            return redirect("main:my_applications")

        application = get_object_or_404(Application, id=application_id)
        new_status = request.POST.get("status")

        if new_status not in ['approved', 'rejected']:
            messages.error(request, "❌ Noto'g'ri status!")
            return redirect("main:application_list")

        try:
            with db_transaction.atomic():
                application.status = new_status
                application.save()

                messages.success(
                    request,
                    f"✅ Ariza status o'{new_status}' bo'ldi!"
                )

                logger.info(
                    f"Application {application.id} status updated to {new_status} by {request.user.username}"
                )

        except Exception as e:
            logger.exception(f"UpdateApplicationStatusView error: {e}")
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")

        return redirect("main:application_list")


class AdminPaymentListView(LoginRequiredMixin, View):
    """Admin Payment Management View"""
    login_url = "main:login"
    template_name = "admin/payment_list.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, "❌ Sizda bu sahifani ko'rish huquqi yo'q!")
            return redirect("main:my_applications")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        payments = Payment.objects.select_related(
            'application__student', 'application__university', 'sponsor'
        ).order_by('-created_at')

        total_count = payments.count()
        pending_count = payments.filter(status='pending').count()
        accepted_count = payments.filter(status='accepted').count()
        rejected_count = payments.filter(status='rejected').count()
        total_amount = payments.filter(status='accepted').aggregate(
            Sum('amount')
        )['amount__sum'] or Decimal('0')

        context = {
            "payments": payments,
            "admin_payment_list_active": "active",
            "total_count": total_count,
            "pending_count": pending_count,
            "accepted_count": accepted_count,
            "rejected_count": rejected_count,
            "total_amount": total_amount,
        }
        return render(request, self.template_name, context)


class UpdatePaymentStatusView(LoginRequiredMixin, View):
    """Update Payment Status View"""
    login_url = "main:login"

    def post(self, request, payment_id, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, "❌ Sizda bu amalni bajarish huquqi yo'q!")
            return redirect("main:payment_list")

        payment = get_object_or_404(Payment, id=payment_id)
        new_status = request.POST.get("status")

        if new_status not in ['accepted', 'rejected']:
            messages.error(request, "❌ Noto'g'ri status!")
            return redirect("main:admin_payment_list")

        try:
            with db_transaction.atomic():
                old_status = payment.status
                payment.status = new_status
                payment.save()

                if new_status == 'accepted':
                    messages.success(
                        request,
                        f"✅ To'lov tasdiqlandi! {payment.sponsor.get_full_name()} → {payment.application.student.get_full_name()}"
                    )
                else:
                    messages.warning(request, f"❌ To'lov rad etildi!")

                logger.info(
                    f"Payment {payment.id} status updated from {old_status} to {new_status} by {request.user.username}"
                )

        except Exception as e:
            logger.exception(f"UpdatePaymentStatusView error: {e}")
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")

        return redirect("main:admin_payment_list")


class UploadDocumentView(LoginRequiredMixin, View):
    """Upload Document to Existing Application"""
    login_url = "main:login"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(self.login_url)
        
        if request.user.role != 'student':
            messages.error(request, "❌ Faqat talabalar hujjat yuklashi mumkin!")
            return redirect("main:student_list")
        
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, application_id, *args, **kwargs):
        application = get_object_or_404(
            Application,
            id=application_id,
            student=request.user
        )

        document_type_id = request.POST.get('document_type')
        uploaded_file = request.FILES.get('file')

        if not document_type_id:
            messages.error(request, "❌ Hujjat turini tanlang!")
            return redirect("main:my_applications")

        if not uploaded_file:
            messages.error(request, "❌ Fayl tanlang!")
            return redirect("main:my_applications")

        try:
            document_type = DocumentType.objects.get(id=document_type_id)

            ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}
            ext = uploaded_file.name.rsplit('.', 1)[-1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                messages.error(
                    request,
                    f"❌ Noto'g'ri fayl turi (.{ext}). Faqat .pdf, .docx, .doc fayl tipi qabul qilinadi."
                )
                return redirect("main:my_applications")

            MAX_FILE_SIZE = 10 * 1024 * 1024
            if uploaded_file.size > MAX_FILE_SIZE:
                messages.error(
                    request,
                    f"❌ Fayl juda katta ({uploaded_file.size / 1024 / 1024:.1f}MB). Maksimal o'lcham: 10MB"
                )
                return redirect("main:my_applications")

            with db_transaction.atomic():
                ApplicationDocument.objects.create(
                    application=application,
                    document_type=document_type,
                    file=uploaded_file
                )

            messages.success(
                request,
                f"✅ Hujjat muvaffaqiyatli yuklandi: {document_type.name}"
            )
            logger.info(
                f"Document uploaded: application={application.id}, "
                f"type={document_type.name}, user={request.user.username}"
            )

        except DocumentType.DoesNotExist:
            messages.error(request, "❌ Hujjat turi topilmadi!")
            logger.error(f"DocumentType not found: id={document_type_id}")
        except Exception as e:
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")
            logger.exception(f"UploadDocumentView error: {e}")

        return redirect("main:my_applications")


class TopupBalanceView(LoginRequiredMixin, View):
    """Balance Top-up View for Sponsors"""
    login_url = "main:login"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(self.login_url)
        
        if request.user.role != 'sponsor':
            messages.error(request, "❌ Faqat sponsorlar hisobni to'ldirishi mumkin!")
            return redirect("main:dashboard")
        
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        import re
        from datetime import datetime
        
        amount_str = request.POST.get('amount', '').strip()
        card_number = request.POST.get('card_number', '').strip().replace(' ', '')
        expiry = request.POST.get('expiry', '').strip()
        cvv = request.POST.get('cvv', '').strip()

        errors = []

        if not amount_str:
            errors.append("❌ To'ldirish summasi kiritilishi shart!")
        else:
            try:
                amount = Decimal(amount_str)
                if amount < 1000:
                    errors.append("❌ Minimal to'ldirish summasi: 1,000 so'm")
                elif amount > 1000000000:
                    errors.append("❌ Maksimal to'ldirish summasi: 1,000,000,000 so'm")
            except (InvalidOperation, ValueError):
                errors.append("❌ Noto'g'ri summa formati!")

        if not card_number:
            errors.append("❌ Karta raqami kiritilishi shart!")
        elif not re.match(r'^\d{16}$', card_number):
            errors.append("❌ Karta raqami 16 ta raqamdan iborat bo'lishi kerak!")

        if not expiry:
            errors.append("❌ Amal qilish muddati kiritilishi shart!")
        elif not re.match(r'^\d{2}/\d{2}$', expiry):
            errors.append("❌ Amal qilish muddati MM/YY formatida bo'lishi kerak!")
        else:
            try:
                month, year = expiry.split('/')
                month = int(month)
                year = int(year) + 2000
                
                if month < 1 or month > 12:
                    errors.append("❌ Noto'g'ri oy!")
                
                current_year = datetime.now().year
                current_month = datetime.now().month
                
                if year < current_year or (year == current_year and month < current_month):
                    errors.append("❌ Kartaning amal qilish muddati tugagan!")
                    
            except ValueError:
                errors.append("❌ Noto'g'ri amal qilish muddati!")

        if not cvv:
            errors.append("❌ CVV kiritilishi shart!")
        elif not re.match(r'^\d{3}$', cvv):
            errors.append("❌ CVV 3 ta raqamdan iborat bo'lishi kerak!")

        if errors:
            for error in errors:
                messages.error(request, error)
            return redirect(request.META.get('HTTP_REFERER', 'main:dashboard'))

        try:
            with db_transaction.atomic():
                sponsor = request.user
                old_balance = sponsor.project_transaction_card or Decimal('0')
                new_balance = old_balance + amount
                
                sponsor.project_transaction_card = new_balance
                sponsor.save()

                logger.info(
                    f"Balance top-up successful: "
                    f"sponsor={sponsor.username}, "
                    f"amount={amount}, "
                    f"old_balance={old_balance}, "
                    f"new_balance={new_balance}, "
                    f"card_last4={card_number[-4:]}"
                )

                messages.success(
                    request,
                    f"✅ Hisobingiz muvaffaqiyatli to'ldirildi! "
                    f"Qo'shilgan summa: {amount:,.0f} so'm. "
                    f"Yangi balans: {new_balance:,.0f} so'm"
                )

        except Exception as e:
            logger.exception(f"TopupBalanceView error: {e}")
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")

        return redirect(request.META.get('HTTP_REFERER', 'main:dashboard'))
"""
STUDENT PROFILE UPDATE VIEW - views.py ga qo'shimcha qo'shish kerak
Bu view student profil modal-da tahrirlangan ma'lumotlarni saqlaydi
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views.generic import View
from django.db import transaction as db_transaction
from django.http import JsonResponse
from .models import User, Region, City, University, Faculty


class UpdateStudentProfileView(LoginRequiredMixin, View):
    """Student profili update view"""
    login_url = "main:login"
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(self.login_url)
        
        if request.user.role != 'student':
            messages.error(request, "❌ Faqat talabalar profilni yangilay oladi!")
            return redirect("main:dashboard")
        
        return super().dispatch(request, *args, **kwargs)
    
    def post(self, request, *args, **kwargs):
        user = request.user
        
        # Form ma'lumotlarini olish
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()
        region_id = request.POST.get('region')
        city_id = request.POST.get('city')
        university_id = request.POST.get('university')
        student_type = request.POST.get('student_type')
        course = request.POST.get('course')
        faculty_id = request.POST.get('faculty')
        
        # Validation errors
        errors = []
        
        # Required fields validation
        if not first_name:
            errors.append("❌ Ismi kiritilishi shart!")
        
        if not last_name:
            errors.append("❌ Familiyasi kiritilishi shart!")
        
        if not email:
            errors.append("❌ Email kiritilishi shart!")
        else:
            # Check if email already exists (excluding current user)
            if User.objects.filter(email=email).exclude(pk=user.pk).exists():
                errors.append("❌ Bu email allaqachon ro'yxatdan o'tgan!")
        
        # Optional fields validation
        if region_id:
            if not Region.objects.filter(id=region_id).exists():
                errors.append("❌ Tanlangan viloyat topilmadi!")
        
        if city_id:
            if not City.objects.filter(id=city_id).exists():
                errors.append("❌ Tanlangan shahar topilmadi!")
        
        if university_id:
            if not University.objects.filter(id=university_id).exists():
                errors.append("❌ Tanlangan universitet topilmadi!")
        
        if student_type and student_type not in ['bachelor', 'magistrature']:
            errors.append("❌ Noto'g'ri o'qish turi!")
        
        if course:
            try:
                course_int = int(course)
                if course_int not in [1, 2, 3, 4, 5, 6]:
                    errors.append("❌ Noto'g'ri kurs!")
            except (ValueError, TypeError):
                errors.append("❌ Kurs noto'g'ri format!")
        
        if faculty_id:
            if not Faculty.objects.filter(id=faculty_id).exists():
                errors.append("❌ Tanlangan fakul'tet topilmadi!")
        
        # Agar xato bo'lsa, JSON orqali qaytarish
        if errors:
            for error in errors:
                messages.error(request, error)
            return redirect(request.META.get('HTTP_REFERER', 'main:dashboard'))
        
        # Barcha tekshiruvdan o'tdi - profilni yangilash
        try:
            with db_transaction.atomic():
                user.first_name = first_name
                user.last_name = last_name
                user.email = email
                user.phone_number = phone_number
                
                # Optional fields
                if region_id:
                    user.region_id = region_id
                
                if city_id:
                    user.city_id = city_id
                
                if university_id:
                    user.university_id = university_id
                
                if student_type:
                    user.student_type = student_type
                
                if course:
                    user.course = int(course)
                
                if faculty_id:
                    user.faculty_id = faculty_id
                
                user.save()
                
                messages.success(
                    request,
                    "✅ Profilingiz muvaffaqiyatli yangilandi!"
                )
                
                logger.info(
                    f"Student profile updated: user={user.username}, "
                    f"name={user.get_full_name()}"
                )
        
        except Exception as e:
            logger.exception(f"UpdateStudentProfileView error: {e}")
            messages.error(request, f"❌ Xatolik yuz berdi: {str(e)}")
        
        return redirect(request.META.get('HTTP_REFERER', 'main:dashboard'))


class GetUniversitiesView(LoginRequiredMixin, View):
    """Universities AJAX view"""
    
    def get(self, request, *args, **kwargs):
        universities = University.objects.all().values('id', 'name').order_by('name')
        return JsonResponse({'universities': list(universities)})


class GetRegionsView(LoginRequiredMixin, View):
    """Regions AJAX view"""
    
    def get(self, request, *args, **kwargs):
        regions = Region.objects.all().values('id', 'name').order_by('name')
        return JsonResponse({'regions': list(regions)})


class GetCitiesByRegionView(LoginRequiredMixin, View):
    """Cities by region AJAX view"""
    
    def get(self, request, region_id, *args, **kwargs):
        try:
            cities = City.objects.filter(
                region_id=region_id
            ).values('id', 'name').order_by('name')
            return JsonResponse({'cities': list(cities)})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)


class GetFacultiesByUniversityView(View):
    """Faculties by university AJAX view"""
    
    def get(self, request, university_id, *args, **kwargs):
        try:
            faculties = Faculty.objects.filter(
                university_id=university_id
            ).values('id', 'name').order_by('name')
            return JsonResponse({'faculties': list(faculties)})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)