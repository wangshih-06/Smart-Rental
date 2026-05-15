import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import EmailLog, User, app, db, send_email


with app.app_context():
    recipient = "3562719235@qq.com"
    subject = "\u667a\u80fd\u623f\u5c4b\u79df\u8d41\u7cfb\u7edf\u90ae\u4ef6\u63d0\u9192\u6d4b\u8bd5"
    body = (
        "\u8fd9\u662f\u4e00\u5c01\u6765\u81ea\u667a\u80fd\u623f\u5c4b\u79df\u8d41\u7cfb\u7edf\u7684\u771f\u5b9e SMTP \u6d4b\u8bd5\u90ae\u4ef6\u3002\n"
        "\u5982\u679c\u4f60\u80fd\u6b63\u5e38\u770b\u5230\u4e2d\u6587\uff0c\u8bf4\u660e QQ \u90ae\u7bb1 SMTP \u548c UTF-8 \u7f16\u7801\u90fd\u5df2\u7ecf\u6b63\u5e38\u3002"
    )
    status, error = send_email(recipient, subject, body)
    user = User.query.filter_by(username="admin").first()
    db.session.add(
        EmailLog(
            user_id=user.id if user else None,
            recipient=recipient,
            subject=subject,
            body=body,
            status=status,
            error=error,
        )
    )
    db.session.commit()
    print(f"status={status}")
    print(f"error={error or ''}")
