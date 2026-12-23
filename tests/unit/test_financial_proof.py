from nirantar.recovery.financial_proof import classify


def test_financial_evidence_is_conservative():
    entry = dict(local_payment_id="p", match="matched", currency="INR", amount=500,
                 settled=True, settlement_id="s", settlement_utr="u")
    observation = dict(snapshot="a", entry=entry)
    p = dict(currency="INR", amount_minor=500, payment_id="p", disputes=[], refunds=[],
             status="captured", settlements=[observation])
    assert classify(p, 500) == ("settled", 500, "a")
    assert classify(dict(p, settlements=[observation, observation]), 500)[0] == "review"
    for bad in [dict(amount=1), dict(settlement_utr=" "), dict(currency="USD"), dict(local_payment_id="other")]:
        assert classify(dict(p, settlements=[dict(observation, entry=entry | bad)]), 500)[0] == "review"
    for status in ("open", "lost", "accepted"):
        assert classify(dict(p, disputes=[status]), 500)[1] is None
    refund = dict(id="r", currency="INR", status="pending", amount=100)
    assert classify(dict(p, refunds=[refund]), 500)[0] == "review"
    partial = dict(p, status="partially_refunded", refunds=[refund, dict(refund, status="processed")])
    assert classify(partial, 500) == ("partially_refunded", 400, None)
    full = dict(p, status="refunded", refunds=[dict(refund, status="processed", amount=500)])
    assert classify(full, 500) == ("refunded", 0, None)
    done = dict(refund, status="processed")
    assert classify(dict(partial, refunds=[done, done]), 500) == ("partially_refunded", 400, None)
    for conflict in [dict(done, status="failed"), dict(refund, amount=250), dict(done, status="unknown")]:
        assert classify(dict(partial, refunds=[done, conflict]), 500)[0] == "review"
