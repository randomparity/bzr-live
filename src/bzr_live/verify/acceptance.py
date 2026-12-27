from collections import Counter

from . import VerifyError

BASELINES = {
    ("triage", "da91edc2887800ba3b59f6817cf80391b2cf7d29ffb5e1641a189ca119ace906"): {
        "restrict-blocker": 13,
    },
    ("smoke", "e0b314e82d71445c00ce948a23a114d1310218565f7ccf708c32c023fde103cb"): {
        "restrict-refund-rounding": 73,
    },
    ("canonical", "a5ff96b8fadbdd04f75030c302c002a446bb822e0eed8c8a6296a44529373a39"): {
        "intake-closed": 722,
        "active-triage-closed": 998,
        "release-blocker-analysis-closed": 1130,
        "post-release-cleanup-closed": 1174,
    },
}


def check(report: tuple[int, Counter[str]] | None, minimum: int) -> None:
    if report is None:
        raise VerifyError(f"missing verification, deficit={minimum}")
    executed, kinds = report
    if executed < minimum or kinds["divergence"] or kinds["unverifiable"]:
        raise VerifyError(
            f"checks={executed} minimum={minimum} deficit={max(0, minimum - executed)} "
            f"divergences={kinds['divergence']} unverifiable={kinds['unverifiable']}")
