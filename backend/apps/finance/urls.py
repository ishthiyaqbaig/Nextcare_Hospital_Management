from django.urls import path

from .views import (
    FinanceAccountDetailView,
    FinanceAccountListCreateView,
    FinancePostingMappingView,
    FinancialPeriodCloseView,
    FinancialPeriodListCreateView,
    GeneralLedgerView,
    JournalEntryDetailView,
    JournalEntryListCreateView,
    JournalEntryPostView,
    PayrollBatchPostView,
    TrialBalanceView,
)

urlpatterns = [
    path("posting-mappings/", FinancePostingMappingView.as_view(), name="fin-posting-mappings"),
    path("accounts/", FinanceAccountListCreateView.as_view(), name="fin-accounts"),
    path("accounts/<uuid:account_id>/", FinanceAccountDetailView.as_view(), name="fin-account-detail"),
    path("periods/", FinancialPeriodListCreateView.as_view(), name="fin-periods"),
    path("periods/<uuid:period_id>/close/", FinancialPeriodCloseView.as_view(), name="fin-period-close"),
    path("journal-entries/", JournalEntryListCreateView.as_view(), name="fin-journal-entries"),
    path("journal-entries/<uuid:entry_id>/", JournalEntryDetailView.as_view(), name="fin-journal-detail"),
    path("journal-entries/<uuid:entry_id>/post/", JournalEntryPostView.as_view(), name="fin-journal-post"),
    path("ledger/<uuid:account_id>/", GeneralLedgerView.as_view(), name="fin-general-ledger"),
    path("trial-balance/", TrialBalanceView.as_view(), name="fin-trial-balance"),
    path("payroll-batches/<uuid:batch_id>/post/", PayrollBatchPostView.as_view(), name="fin-payroll-batch-post"),
]
