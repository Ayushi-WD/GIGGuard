from uuid import uuid4
import httpx
import jwt
from app.auth_utils import verify_supabase_jwt


def test_supabase_auth_validates_remote_identity(monkeypatch, client):
    monkeypatch.setenv('SUPABASE_URL', 'https://example.supabase.co')
    monkeypatch.setenv('SUPABASE_ANON_KEY', 'test-public-key')
    monkeypatch.setenv('AUTH_ENFORCED', 'true')
    uid = str(uuid4())
    token = jwt.encode({'sub': uid}, 'test-key-with-32-characters-long', algorithm='HS256')
    def fake_get(url, **kwargs):
        assert url == 'https://example.supabase.co/auth/v1/user'
        assert kwargs['headers']['Authorization'] == 'Bearer ' + token
        return httpx.Response(200, json={'id': uid, 'email': 'test@example.invalid', 'role': 'authenticated', 'email_confirmed_at': '2026-01-01', 'user_metadata': {'role': 'admin', 'full_name': 'Test Worker'}})
    monkeypatch.setattr(httpx, 'get', fake_get)
    headers = {'Authorization': 'Bearer ' + token}
    response = client.get('/auth/me', headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()['role'] == 'worker'
    assert response.json()['id'] == uid
    assert client.get('/profile/status', headers=headers).status_code == 200
    monkeypatch.setenv('PHONE_VERIFICATION_REQUIRED', 'false')
    response = client.put('/profile/activation/1', headers=headers, json={'full_name':'Test Worker','date_of_birth':'2000-01-01','phone_number':'9871234560','phone_verified':True})
    assert response.status_code == 200, response.text
    assert not response.json()['saved_data'].get('phone_verified')
    assert response.json()['activation_step'] == 2
    assert client.get('/admin/verifications', headers=headers).status_code == 403


def test_rejected_token_is_not_accepted(monkeypatch, client):
    monkeypatch.setenv('SUPABASE_URL', 'https://example.supabase.co')
    monkeypatch.setenv('SUPABASE_ANON_KEY', 'test-public-key')
    monkeypatch.setenv('AUTH_ENFORCED', 'true')
    token = jwt.encode({'sub': str(uuid4())}, 'test-key-with-32-characters-long', algorithm='HS256')
    monkeypatch.setattr(httpx, 'get', lambda *a, **kw: httpx.Response(401))
    assert verify_supabase_jwt(token) is None
    assert client.get('/auth/me', headers={'Authorization':'Bearer '+token}).status_code == 401


def test_prototype_can_submit_without_faking_phone_or_kyc(monkeypatch, client):
    import base64
    from app.services.identity import is_valid_aadhaar_verhoeff
    from app.auth_utils import create_token
    from app.models import User, UserRole
    from app.database import make_session_factory
    from app.main import app
    monkeypatch.setenv('AUTH_ENFORCED', 'true')
    monkeypatch.setenv('PHONE_VERIFICATION_REQUIRED', 'false')
    with app.state.session_factory() as db:
        user = User(username='prototype-test', password_hash='unused', role=UserRole.WORKER)
        db.add(user); db.commit()
        headers = {'Authorization':'Bearer '+create_token(user.id)}
    def put(step, data):
        response = client.put(f'/profile/activation/{step}', json=data, headers=headers)
        assert response.status_code == 200, response.text
    def post(path, data):
        response = client.post(path, json=data, headers=headers)
        assert response.status_code == 200, response.text
        return response.json()
    put(1, {'full_name':'Test Worker','date_of_birth':'2000-01-01','phone_number':'9871234560','phone_verified': True})
    put(2, {'city':'Mumbai','months_on_platform':12,'platforms':['Swiggy'],'partner_id':'TEST-1'})
    monkeypatch.setattr('app.routers.profile.save_private_data_url', lambda *a: ('test/ref.png', {'quality_ok':True}))
    post('/profile/platform-proof', {'data_url':'data:image/png;base64,'+base64.b64encode(b'x'*32).decode()})
    sample = next('23456789012'+str(i) for i in range(10) if is_valid_aadhaar_verhoeff('23456789012'+str(i)))
    result = post('/profile/aadhaar/verify', {'aadhaar_number':sample})
    assert result['check_completed'] and not result['verified']
    put(3, {'aadhaar_verified':True})
    post('/profile/selfie', {'data_url':'data:image/png;base64,'+base64.b64encode(b'x'*32).decode()})
    put(4, {})
    put(5, {'nominees':[{'name':'Test Nominee','relationship':'Parent','phone':'9871234561','date_of_birth':'1970-01-01','share_percentage':100}]})
    put(6, {'consent_accepted':True})
    response = client.post('/profile/submit', headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()['profile_status'] == 'under_review'
    assert not response.json()['saved_data']['aadhaar_verified']
    assert not response.json()['saved_data']['phone_verified']
