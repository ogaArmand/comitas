from django.urls import path
from . import views
from apps.hr import views as hr_views

app_name = 'web'

urlpatterns = [
    # ── Home / Auth ──────────────────────────────────────────────────────────
    # path('',        views.HomeView.as_view(),   name='home'),
    path('login/',  views.LoginView.as_view(),  name='login'),
    path('', views.VitrineView.as_view(), name='vitrine'),
    path('logout/', views.logout_view,          name='logout'),

    # ── Dashboards ───────────────────────────────────────────────────────────
    path('dashboard/',        views.DashboardView.as_view(),       name='dashboard'),
    path('doctor-dashboard/', views.DoctorDashboardView.as_view(), name='doctor-dashboard'),
    path('secretary-dashboard/', views.SecretaryDashboardView.as_view(), name='secretary-dashboard'),
    path('agent-dashboard/', views.AgentDashboardView.as_view(), name='agent-dashboard'),
    path('accountant-dashboard/', views.AccountantDashboardView.as_view(), name='accountant-dashboard'),
    path('hr-role-dashboard/', views.HRDashboardView.as_view(), name='hr-role-dashboard'),
    # ── Patients ─────────────────────────────────────────────────────────────
    path('patients/',             views.PatientListView.as_view(),   name='patients'),
    path('patients/new/',         views.PatientCreateView.as_view(), name='patient-create'),
    path('patients/<uuid:pk>/',   views.PatientDetailView.as_view(), name='patient-detail'),

    # ── Rendez-vous ──────────────────────────────────────────────────────────
    path('appointments/',                      views.AppointmentListView.as_view(),   name='appointments'),
    path('appointments/new/',                  views.AppointmentCreateView.as_view(), name='appointment-create'),
    path('appointments/<uuid:pk>/assign/',     views.AppointmentAssignView.as_view(), name='appointment-assign'),

    # ── Consultations ────────────────────────────────────────────────────────
    path('consultations/',                              views.ConsultationListView.as_view(),            name='consultations'),
    path('consultations/new/',                          views.ConsultationCreateView.as_view(),          name='consultation-create'),
    path('consultations/<uuid:pk>/',                    views.ConsultationDetailView.as_view(),          name='consultation-detail'),
    path('consultations/from-appointment/<uuid:pk>/',   views.ConsultationFromAppointmentView.as_view(), name='consultation-from-appointment'),

    # ── Prescriptions / Ordonnances ──────────────────────────────────────────
    path('prescriptions/new/',        views.PrescriptionCreateView.as_view(), name='prescription-create'),
    path('prescriptions/<uuid:pk>/',  views.PrescriptionDetailView.as_view(), name='prescription-detail'),

    # ── Factures ─────────────────────────────────────────────────────────────
    path('invoices/',             views.InvoiceListView.as_view(),   name='invoices'),
    path('invoices/new/',         views.InvoiceCreateView.as_view(), name='invoice-create'),
    path('invoices/<uuid:pk>/',   views.InvoiceDetailView.as_view(), name='invoice-detail'),

    # ── Configuration ────────────────────────────────────────────────────────
    path('config/pricing/', views.PricingConfigView.as_view(), name='pricing-config'),

    # ── Produits ─────────────────────────────────────────────────────────────
    path('products/', views.ProductListView.as_view(), name='products'),

    # ── AJAX ─────────────────────────────────────────────────────────────────
    path('consultations-by-patient/', views.ConsultationsByPatientView.as_view(), name='consultations-by-patient'),

    # Suivi terrain
    path('tracking/', views.TrackingDashboardView.as_view(), name='tracking-dashboard'),
    # path('accounting/',                 views.AccountingDashboardView.as_view(), name='accounting-dashboard'),
    path('accounting/expenses/',        views.ExpenseListView.as_view(),         name='expense-list'),
    path('accounting/expenses/new/',    views.ExpenseCreateView.as_view(),       name='expense-create'),
    path('accounting/expenses/<uuid:pk>/', views.ExpenseDetailView.as_view(),   name='expense-detail'),
    path('accounting/salaries/',        views.SalaryListView.as_view(),          name='salary-list'),

    # ── RH / Personnel ───────────────────────────────────────────────────────────
    path('hr/',                         views.HRDashboardView.as_view(),         name='hr-dashboard'),
    path('hr/staff/',                   views.StaffListView.as_view(),            name='staff-list'),
    path('hr/staff/new/',              views.StaffCreateView.as_view(),          name='staff-create'),
    path('hr/staff/<uuid:pk>/',         views.StaffDetailView.as_view(),          name='staff-detail'),
    path('hr/leaves/',                  views.LeaveListView.as_view(),            name='leave-list'),
    path('hr/leaves/new/',              views.LeaveCreateView.as_view(),          name='leave-create'),
    path('hr/leaves/<uuid:pk>/review/', views.LeaveReviewView.as_view(),          name='leave-review'),



    # ── Documents RH ──────────────────────────────────────────────────────────────
    path('hr/documents/',                views.HRDocumentListView.as_view(),     name='hr-doc-list'),
    path('hr/documents/<uuid:pk>/',      views.HRDocumentReviewView.as_view(),   name='hr-doc-review'),
    path('hr/documents/<uuid:pk>/dl/',   views.HRDocumentDownloadView.as_view(), name='hr-doc-download'),

    # ── Espace employé (accessible à tous les rôles) ──────────────────────────────
    path('my-documents/',                views.MyDocumentsView.as_view(),     name='my-documents'),
    path('my-documents/request/',        views.RequestDocumentView.as_view(), name='request-document'),

    # ── Comptabilité ──────────────────────────────────────────────────────────────
    path('accounting/',                     views.AccountingDashboardView.as_view(), name='accounting-dashboard'),
    path('accounting/expenses/',            views.ExpenseListView.as_view(),         name='expense-list'),
    path('accounting/expenses/new/',        views.ExpenseCreateView.as_view(),       name='expense-create'),
    path('accounting/expenses/<uuid:pk>/',  views.ExpenseDetailView.as_view(),       name='expense-detail'),
    path('accounting/salaries/',            views.SalaryListView.as_view(),          name='salary-list'),

    path('accounting/journals/', views.JournalListView.as_view(), name='accounting-journal-list'),
    path('accounting/accounts/', views.AccountListView.as_view(), name='accounting-account-list'),
    path('accounting/third-parties/', views.ThirdPartyListView.as_view(), name='accounting-third-party-list'),
    path('accounting/entries/', views.AccountingEntryListView.as_view(), name='accounting-entry-list'),
    path('accounting/entries/new/', views.AccountingEntryCreateView.as_view(), name='accounting-entry-create'),
    path('accounting/balance/', views.AccountingBalanceView.as_view(), name='accounting-balance'),

    path('accounting/general-ledger/', views.AccountingGeneralLedgerView.as_view(), name='accounting-general-ledger'),
    path('accounting/third-party-balance/', views.AccountingThirdPartyBalanceView.as_view(), name='accounting-third-party-balance'),
    path('accounting/third-party-ledger/', views.AccountingThirdPartyLedgerView.as_view(), name='accounting-third-party-ledger'),

    path("accounting/payroll/profiles/", views.PayrollProfileListView.as_view(), name="payroll-profile-list"),
    path("accounting/payroll/components/", views.PayrollComponentListView.as_view(), name="payroll-component-list"),
    path("accounting/payroll/runs/", views.PayrollRunListView.as_view(), name="payroll-run-list"),
    path("accounting/payroll/runs/<uuid:pk>/generate/", views.PayrollRunGenerateView.as_view(), name="payroll-run-generate"),
    path("accounting/payslips/", views.PayslipListView.as_view(), name="payslip-list"),
    path("accounting/payslips/<uuid:pk>/", views.PayslipDetailView.as_view(), name="payslip-detail"),
    path("accounting/payslips/<uuid:pk>/pdf/", views.PayslipPDFView.as_view(), name="payslip-pdf"),
    path("accounting/payroll/runs/<uuid:pk>/post/",views.PayrollRunPostView.as_view(),name="payroll-run-post"),
    path("accounting/payroll/runs/<uuid:pk>/prepare/",views.PayrollRunPrepareView.as_view(),name="payroll-run-prepare"),
    path("accounting/payroll/runs/new/",views.PayrollRunCreateView.as_view(),name="payroll-run-create"),
    path("accounting/payroll/runs/<uuid:pk>/supplementary/",views.PayrollRunCreateSupplementaryView.as_view(),name="payroll-run-create-supplementary"),
    
    path("hr/staff/", hr_views.HRStaffListView.as_view(), name="hr-staff-list"),
    path("hr/staff/new/", hr_views.HRStaffCreateView.as_view(), name="hr-staff-create"),
    # path("hr/staff/<uuid:pk>/edit/", hr_views.HRStaffUpdateView.as_view(), name="hr-staff-update"),
    path("hr/staff/<uuid:pk>/edit/", hr_views.staff_update_view, name="staff-update"),

    path("accounting/income-statement/",views.AccountingIncomeStatementView.as_view(),name="accounting-income-statement"),
    path("accounting/balance-sheet/",views.AccountingBalanceSheetView.as_view(),name="accounting-balance-sheet"),
    path("accounting/financial-dashboard/",views.AccountingFinancialDashboardView.as_view(),name="accounting-financial-dashboard"),


    path('accounting/purchase-orders/',        views.PurchaseOrderListView.as_view(),   name='purchase-order-list'),
    path('accounting/purchase-orders/new/',    views.PurchaseOrderCreateView.as_view(), name='purchase-order-create'),
    path('accounting/purchase-orders/<uuid:pk>/', views.PurchaseOrderDetailView.as_view(), name='purchase-order-detail'),

    path('my/',               views.PatientSelfDashboardView.as_view(),     name='patient-self-dashboard'),
    path('my/appointments/',  views.PatientSelfAppointmentsView.as_view(),  name='patient-self-appointments'),
    path('my/invoices/',      views.PatientSelfInvoicesView.as_view(),      name='patient-self-invoices'),
    path('my/prescriptions/', views.PatientSelfPrescriptionsView.as_view(), name='patient-self-prescriptions'),
    path('dashboard/vitrine-config/', views.VitrineConfigView.as_view(), name='vitrine-config'),
    path('vitrine/', views.VitrineView.as_view(), name='vitrine'),
    path('dashboard/analytics/', views.AnalyticsDashboardView.as_view(), name='analytics-dashboard'),
]
