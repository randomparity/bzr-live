"""Reviewed aliases for Rosa Marin at the four canonical release boundaries."""

from ..scenario import JournalStore, ValidatedScenario
from . import VerifyError, acceptance
from .expected import fold
from .runner import check_nothing_after, resolve_ids, split_at

REPORT = "catalog-product-page-shows-the-list-pric"
CART = "cart-merged-guest-cart-loses-quantities"
STOREFRONT = "release-4-0-storefront"
EXPORT = "exports-two-schedules-write-to-the-same"
TRACKERS = frozenset({
    STOREFRONT, "release-4-0-mobile", "release-4-0-payments",
    "release-4-0-fulfillment", "release-4-0-identity", "release-4-0-insights",
})

_KEPT = frozenset({
    "gateway-3-d-secure-challenge-times-out-b",
    "gateway-capture-fails-for-orders-older-t",
    "gateway-declined-cards-show-a-generic-se",
    "gateway-gateway-credentials-are-written",
    "gateway-gateway-health-check-reports-suc",
    "gateway-partner-acquirer-drops-the-refer",
    "gateway-retry-loop-resubmits-an-already",
    "ledger-concurrent-postings-break-the-run",
    "ledger-duplicate-webhook-creates-a-secon",
    "ledger-fee-accrual-ignores-refunded-tran",
    "ledger-gift-card-liability-is-never-rele",
    "ledger-payout-file-sends-partner-balance",
    "ledger-reversal-of-a-split-order-leaves",
    "ledger-settlement-report-is-off-by-one-c",
    "refunds-partial-refund-rounds-a-cent-awa",
    "refunds-refund-can-exceed-the-captured-a",
    "refunds-refund-email-is-sent-before-the",
    "refunds-refund-status-stays-pending-fore",
    "refunds-refunds-for-closed-cards-fail-wi",
    "refunds-shipping-fee-is-not-refunded-for",
    "refunds-store-credit-refunds-expire-afte",
    "release-4-0-payments",
    "subscriptions-card-update-does-not-retry",
    "subscriptions-dunning-retries-all-fire-i",
    "subscriptions-paused-subscriptions-resum",
    "subscriptions-plan-downgrade-takes-effec",
    "subscriptions-renewal-charges-a-cancelle",
})
_MOVED = frozenset({
    "gateway-currency-with-no-minor-unit-is-c",
    "gateway-wallet-payments-skip-the-address",
    "ledger-entries-posted-near-midnight-land",
    "ledger-ledger-export-omits-manual-adjust",
    "ledger-nightly-close-locks-checkout-for",
    "refunds-agent-limit-can-be-bypassed-by-s",
    "refunds-exchange-refunds-use-today-s-rat",
    "subscriptions-annual-invoices-show-a-mon",
    "subscriptions-family-plan-allows-more-me",
    "subscriptions-trial-reminder-arrives-aft",
})
PAYMENTS = {
    "release-blocker-analysis-closed": (_KEPT | _MOVED, frozenset()),
    "post-release-cleanup-closed": (_KEPT, _MOVED),
}


def resolve(scenario: ValidatedScenario, store: JournalStore, through: str) -> dict[str, int]:
    """Resolve the pinned checkout's aliases after acceptance at this exact event."""
    reviewed = acceptance.BASELINES.get((scenario.name, scenario.digest), {})
    if scenario.name != "canonical" or through not in reviewed:
        raise VerifyError(
            f"no reviewed canonical boundary {through!r} for digest {scenario.digest}")
    # A verifier prefix retains the original digest but hides later journal events.
    if not scenario.events or scenario.events[-1].name != "post-release-cleanup-closed":
        raise VerifyError("load the complete canonical scenario before resolving a boundary")
    prefix, later = split_at(scenario, through)
    check_nothing_after(through, later, store)
    resolved = resolve_ids(prefix, store)
    bugs = fold(prefix).bugs
    if through in PAYMENTS:
        for milestone, aliases in zip(("pay-m-4-0", "pay-m-4-1"), PAYMENTS[through], strict=True):
            actual = {a for a, b in bugs.items() if b.scalars.get("target_milestone") == milestone}
            if actual != aliases:
                raise VerifyError(f"{through} {milestone} differs from reviewed aliases: "
                                  f"{sorted(aliases ^ actual)}")
    ids = {}
    for alias in bugs:
        key = f"bug:{alias}"
        if key not in resolved:
            raise VerifyError(f"{through}: missing {key} ID in the completed journal")
        ids[alias] = resolved[key]
    if len(set(ids.values())) != len(ids):
        raise VerifyError(f"{through}: repeated bug ID in the completed journal")
    return ids
