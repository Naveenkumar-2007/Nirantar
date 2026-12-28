from fastapi.testclient import TestClient
from deploy.showcase.server import app

def test_public_replay():
    with TestClient(app) as client:
        for case in range(8):
            payload={"case":case,"cap":2}
            def check(**kw):
                return client.get('/api/replay',params={**payload,**kw})
            assert check().status_code==200
            assert check(stage="approve").status_code==(200 if case in (1,2) else 409)
            for rule in ["opted-out","paid","duplicate","disputed","no-consent","cancelled"]:
                assert check(advanced=True,stage="approve",check=rule).status_code==409
            assert check(advanced=True,cap=1,stage="approve").status_code==409
            if case in (0,1,2,4,5):
                result=check(advanced=True,stage="settle").json()
                assert result["settled"] and not result["bank_matched"]
                assert result==check(advanced=True,stage="settle").json()
                if case==2:
                    assert result["captured_minor"]==3000000
        assert check(case=10).status_code==422
        assert client.get("/platform").status_code==404
