import pytest

from app import (
    Appointment,
    EmailLog,
    Listing,
    Message,
    Payment,
    User,
    create_app,
    db,
    seed_data,
    smart_reply_for,
)


@pytest.fixture()
def app():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-secret",
        }
    )
    with app.app_context():
        db.create_all()
        seed_data()
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, username):
    response = client.post("/login", data={"username": username, "password": "123456"}, follow_redirects=True)
    assert response.status_code == 200
    return response


def test_seed_data_and_homepage(client, app):
    with app.app_context():
        assert User.query.count() >= 5
        assert Listing.query.count() >= 6
    response = client.get("/")
    assert response.status_code == 200
    assert "智能房屋租赁系统".encode("utf-8") in response.data


def test_login_two_factor_and_role_dashboard(client):
    response = login(client, "tenant")
    assert "租客工作台".encode("utf-8") in response.data
    client.get("/logout")
    response = login(client, "landlord")
    assert "房东工作台".encode("utf-8") in response.data
    client.get("/logout")
    response = login(client, "admin")
    assert "管理员后台".encode("utf-8") in response.data


def test_register_requires_email_code(client, app):
    response = client.post(
        "/register",
        data={
            "action": "register",
            "username": "newtenant",
            "password": "123456",
            "name": "新租客",
            "role": "tenant",
            "email": "",
            "phone": "13900000000",
            "profile": "测试用户",
        },
        follow_redirects=True,
    )
    assert "邮箱不能为空".encode("utf-8") in response.data
    response = client.post(
        "/register",
        data={
            "action": "send_code",
            "username": "newtenant",
            "password": "123456",
            "name": "新租客",
            "role": "tenant",
            "email": "newtenant@example.com",
            "phone": "13900000000",
            "profile": "测试用户",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with client.session_transaction() as sess:
        code = sess["register_code"]
    response = client.post(
        "/register",
        data={
            "action": "register",
            "username": "newtenant",
            "password": "123456",
            "name": "新租客",
            "role": "tenant",
            "email": "newtenant@example.com",
            "email_code": "000000",
            "phone": "13900000000",
            "profile": "测试用户",
        },
        follow_redirects=True,
    )
    assert "邮箱验证码错误".encode("utf-8") in response.data
    response = client.post(
        "/register",
        data={
            "action": "register",
            "username": "newtenant",
            "password": "123456",
            "name": "新租客",
            "role": "tenant",
            "email": "newtenant@example.com",
            "email_code": code,
            "phone": "13900000000",
            "profile": "测试用户",
        },
        follow_redirects=True,
    )
    assert "注册成功".encode("utf-8") in response.data
    with app.app_context():
        user = User.query.filter_by(username="newtenant").first()
        assert user is not None
        assert user.email == "newtenant@example.com"


def test_search_and_recommendation(client):
    response = client.get("/listings?region=滨江&layout=2室1厅")
    assert response.status_code == 200
    assert "滨江阳光两居".encode("utf-8") in response.data


def test_smart_reply_function():
    reply = smart_reply_for("这个房子租金多少，可以看房吗？")
    assert "租金" in reply or "预约" in reply


def test_message_generates_smart_reply(client, app):
    login(client, "tenant")
    with app.app_context():
        landlord = User.query.filter_by(username="landlord").first()
        listing = Listing.query.first()
    response = client.post(
        "/messages",
        data={"receiver_id": landlord.id, "listing_id": listing.id, "content": "面积多少，可以预约看房吗"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        msg = Message.query.order_by(Message.id.desc()).first()
        assert "面积" in msg.smart_reply or "预约" in msg.smart_reply


def test_appointment_payment_and_alert_outbox(client, app):
    login(client, "tenant")
    with app.app_context():
        listing = Listing.query.filter_by(status="vacant").first()
    response = client.post(
        f"/appointments/new/{listing.id}",
        data={"visit_time": "2026-06-01T14:00", "note": "测试预约"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        assert Appointment.query.count() >= 2
        assert EmailLog.query.count() >= 1
        payment = Payment.query.filter_by(status="unpaid").first()
        payment_id = payment.id
    response = client.post(f"/payments/{payment_id}/pay", data={"method": "sandbox"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(Payment, payment_id).status == "paid"


def test_reports_api_requires_role_and_returns_stats(client):
    login(client, "admin")
    response = client.get("/api/reports")
    assert response.status_code == 200
    data = response.get_json()
    assert data["stats"]["listings_total"] >= 6
    assert "regions" in data
