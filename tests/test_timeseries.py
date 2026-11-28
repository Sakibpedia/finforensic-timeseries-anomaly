from finforensic_timeseries_anomaly.timeseries import analyze

def test_flag_spike():
    rows = [{"value": v} for v in (10, 10, 10, 100)]
    assert analyze(rows)["flagged"][0]["index"] == 3

def test_short_series():
    assert analyze([{"value": 1}])["flagged"] == []
