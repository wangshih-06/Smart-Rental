import base64
import csv
import html
import hashlib
import json
import logging
import os
import random
import re
import smtplib
import ssl
import sys
import time
import traceback
from datetime import datetime, timedelta
from email.message import EmailMessage
from functools import wraps
from io import StringIO
from urllib import request as urlrequest
from urllib.error import URLError

from flask import (
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, inspect, or_, text
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()

ROLE_TENANT = "tenant"
ROLE_LANDLORD = "landlord"
ROLE_ADMIN = "admin"


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    phone = db.Column(db.String(80), default="")
    encrypted_profile = db.Column(db.Text, default="")
    login_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    listings = db.relationship("Listing", backref="landlord", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def profile_text(self):
        return decrypt_text(self.encrypted_profile)

    @profile_text.setter
    def profile_text(self, value):
        self.encrypted_profile = encrypt_text(value or "")


class Listing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    landlord_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    address = db.Column(db.String(240), nullable=False)
    region = db.Column(db.String(80), nullable=False)
    business_area = db.Column(db.String(80), default="")
    community = db.Column(db.String(100), default="")
    house_type = db.Column(db.String(80), nullable=False)
    area = db.Column(db.Float, nullable=False)
    rent = db.Column(db.Integer, nullable=False)
    deposit = db.Column(db.Integer, nullable=False)
    decoration = db.Column(db.String(80), default="")
    layout = db.Column(db.String(80), nullable=False)
    surroundings = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="vacant")
    approval_status = db.Column(db.String(30), default="approved")
    photos = db.Column(db.Text, default="")
    video_url = db.Column(db.String(300), default="")
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    views = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    appointments = db.relationship("Appointment", backref="listing", lazy=True)
    contracts = db.relationship("Contract", backref="listing", lazy=True)

    @property
    def photo_list(self):
        return [item.strip() for item in (self.photos or "").splitlines() if item.strip()]

    @property
    def cover_photo(self):
        photos = self.photo_list
        if photos:
            return photos[0]
        return "https://images.pexels.com/photos/1643383/pexels-photo-1643383.jpeg"

    @property
    def status_label(self):
        labels = {"vacant": "空闲", "rented": "已出租", "repairing": "维修中", "offline": "已下架"}
        return labels.get(self.status, self.status)


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=True)
    content = db.Column(db.Text, nullable=False)
    smart_reply = db.Column(db.Text, default="")
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sender = db.relationship("User", foreign_keys=[sender_id])
    receiver = db.relationship("User", foreign_keys=[receiver_id])
    listing = db.relationship("Listing")


class News(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), default="绉熻祦")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    author = db.relationship("User")


class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    visit_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(30), default="pending")
    note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tenant = db.relationship("User")


class Contract(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    landlord_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    monthly_rent = db.Column(db.Integer, nullable=False)
    deposit = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(30), default="draft")
    content = db.Column(db.Text, default="")
    pdf_path = db.Column(db.String(300), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tenant = db.relationship("User", foreign_keys=[tenant_id])
    landlord = db.relationship("User", foreign_keys=[landlord_id])


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contract.id"), nullable=False)
    tenant_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    landlord_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    paid_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(30), default="unpaid")
    method = db.Column(db.String(40), default="sandbox")

    contract = db.relationship("Contract")
    tenant = db.relationship("User", foreign_keys=[tenant_id])
    landlord = db.relationship("User", foreign_keys=[landlord_id])


class Repair(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="submitted")
    result = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tenant = db.relationship("User")
    listing = db.relationship("Listing")


class Complaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="submitted")
    result = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tenant = db.relationship("User")
    listing = db.relationship("Listing")


class SystemLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    action = db.Column(db.String(80), nullable=False)
    detail = db.Column(db.Text, default="")
    ip_address = db.Column(db.String(80), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")


class EmailLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    recipient = db.Column(db.String(160), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(40), default="queued")
    error = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")


class SmsLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    recipient = db.Column(db.String(80), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(40), default="queued")
    error = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")


class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")
    listing = db.relationship("Listing")


class ViewingHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    viewed_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")
    listing = db.relationship("Listing")


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey("listing.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    service_rating = db.Column(db.Integer, default=5)
    comment = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")
    listing = db.relationship("Listing")


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, default="")
    category = db.Column(db.String(50), default="system")
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User")


def create_app(test_config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "smart-rental-demo-secret")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL",
        "sqlite:///smart_rental_complete.db",
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    # SQLite 多线程兼容（Waitress/gunicorn 等多线程 WSGI 服务器需要）
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_pre_ping": True,
        "connect_args": {"check_same_thread": False},
    }
    if test_config:
        app.config.update(test_config)
    db.init_app(app)

    # 设置错误日志，捕获完整 traceback
    error_log = logging.getLogger("app_errors")
    error_log.setLevel(logging.DEBUG)
    if not error_log.handlers:
        log_dir = os.path.dirname(os.path.abspath(__file__))
        fh = logging.FileHandler(os.path.join(log_dir, "app_errors.log"), encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s: %(message)s"))
        error_log.addHandler(fh)
        sh = logging.StreamHandler(sys.stderr)
        sh.setLevel(logging.DEBUG)
        sh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s: %(message)s"))
        error_log.addHandler(sh)

    @app.before_request
    def log_request():
        error_log.info(f"--> {request.method} {request.path} from {request.remote_addr}")

    @app.errorhandler(Exception)
    def handle_exception(e):
        error_log.error(f"UNHANDLED ERROR on {request.method} {request.path}: {type(e).__name__}: {e}")
        error_log.error(traceback.format_exc())
        # 如果是 HTTPException，使用原始处理
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return e.get_response()
        return render_template("error.html", message="服务器内部错误，请稍后再试。"), 500

    register_routes(app)
    register_cli(app)
    register_template_filters(app)

    # 初始化数据库（首次启动自动建表）
    with app.app_context():
        ensure_database(app)
        seed_data()

    return app


def encrypt_text(value):
    if not value:
        return ""
    key = hashlib.sha256(os.environ.get("SECRET_KEY", "smart-rental-demo-secret").encode()).digest()
    raw = value.encode("utf-8")
    encrypted = bytes(raw[i] ^ key[i % len(key)] for i in range(len(raw)))
    return base64.urlsafe_b64encode(encrypted).decode("ascii")


def decrypt_text(value):
    if not value:
        return ""
    try:
        key = hashlib.sha256(os.environ.get("SECRET_KEY", "smart-rental-demo-secret").encode()).digest()
        raw = base64.urlsafe_b64decode(value.encode("ascii"))
        decrypted = bytes(raw[i] ^ key[i % len(key)] for i in range(len(raw)))
        return decrypted.decode("utf-8")
    except Exception:
        return ""


def ensure_runtime_schema():
    inspector = inspect(db.engine)
    table_names = set(inspector.get_table_names())

    if "listing" in table_names:
        listing_columns = {col["name"] for col in inspector.get_columns("listing")}
        if "approval_status" not in listing_columns:
            db.session.execute(text("ALTER TABLE listing ADD COLUMN approval_status VARCHAR(30) DEFAULT 'approved'"))
        if "latitude" not in listing_columns:
            db.session.execute(text("ALTER TABLE listing ADD COLUMN latitude DOUBLE NULL"))
        if "longitude" not in listing_columns:
            db.session.execute(text("ALTER TABLE listing ADD COLUMN longitude DOUBLE NULL"))

    if "message" in table_names:
        message_columns = {col["name"] for col in inspector.get_columns("message")}
        if "is_read" not in message_columns:
            db.session.execute(text("ALTER TABLE message ADD COLUMN is_read BOOLEAN DEFAULT FALSE"))

    if "contract" in table_names:
        contract_columns = {col["name"] for col in inspector.get_columns("contract")}
        if "pdf_path" not in contract_columns:
            db.session.execute(text("ALTER TABLE contract ADD COLUMN pdf_path VARCHAR(300) DEFAULT ''"))

    db.create_all()
    db.session.commit()


def add_notification(user_id, title, body, category="system"):
    db.session.add(Notification(user_id=user_id, title=title, body=body, category=category))


def is_favorited(user_id, listing_id):
    if not user_id:
        return False
    return Favorite.query.filter_by(user_id=user_id, listing_id=listing_id).first() is not None


def mark_messages_read(user_id):
    unread = Message.query.filter_by(receiver_id=user_id, is_read=False).all()
    for item in unread:
        item.is_read = True


def generate_contract_pdf(contract):
    base_dir = os.path.join(os.path.dirname(__file__), "static", "generated")
    os.makedirs(base_dir, exist_ok=True)
    filename = f"contract_{contract.id}.txt"
    path = os.path.join(base_dir, filename)
    content = (
        f"智能房屋租赁系统电子合同\n"
        f"合同编号：{contract.id}\n"
        f"房源：{contract.listing.title}\n"
        f"房东：{contract.landlord.name}\n"
        f"租客：{contract.tenant.name}\n"
        f"租期：{contract.start_date} 至 {contract.end_date}\n"
        f"月租：{contract.monthly_rent} 元\n"
        f"押金：{contract.deposit} 元\n"
        f"条款：{contract.content}\n"
    )
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    contract.pdf_path = f"/static/generated/{filename}"


def generate_monthly_bills():
    contracts = Contract.query.filter_by(status="active").all()
    created = 0
    today = datetime.utcnow().date()
    for contract in contracts:
        latest = (
            Payment.query.filter_by(contract_id=contract.id)
            .order_by(Payment.due_date.desc())
            .first()
        )
        next_due = latest.due_date + timedelta(days=30) if latest else today
        if next_due <= today + timedelta(days=45):
            exists = Payment.query.filter_by(contract_id=contract.id, due_date=next_due).first()
            if not exists:
                db.session.add(
                    Payment(
                        contract_id=contract.id,
                        tenant_id=contract.tenant_id,
                        landlord_id=contract.landlord_id,
                        amount=contract.monthly_rent,
                        due_date=next_due,
                        status="unpaid",
                        method="auto_bill",
                    )
                )
                add_notification(contract.tenant_id, "新租金账单已生成", f"{contract.listing.title} 的账单已生成，截止日期为{next_due}。", "payment")
                created += 1
    return created


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def invite_code_for_user(user):
    if not user:
        return ""
    raw = f"{user.id}:{os.environ.get('SECRET_KEY', 'smart-rental-demo-secret')}"
    token = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:10].upper()
    return f"U{user.id}-{token}"


def parse_invite_code(invite_code):
    if not invite_code or "-" not in invite_code or not invite_code.startswith("U"):
        return None
    uid_part = invite_code.split("-", 1)[0][1:]
    if not uid_part.isdigit():
        return None
    user = db.session.get(User, int(uid_part))
    if not user:
        return None
    return user if invite_code == invite_code_for_user(user) else None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("璇峰厛鐧诲綍銆?", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapper


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                flash("璇峰厛鐧诲綍銆?", "error")
                return redirect(url_for("login"))
            if user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def log_action(action, detail=""):
    user = current_user()
    db.session.add(
        SystemLog(
            user_id=user.id if user else None,
            action=action,
            detail=detail,
            ip_address=request.headers.get("X-Forwarded-For", request.remote_addr or ""),
        )
    )


def smart_reply_for(message, listing=None):
    text = (message or "").lower()
    if "价格" in message or "租金" in message or "多少钱" in message:
        if listing:
            return f"该房源月租为 {listing.rent} 元，押金 {listing.deposit} 元"
        return "请告知您感兴趣的房源，我会为您查询具体价格。"
    if "面积" in message:
        if listing:
            return f"该房源面积为 {listing.area:g} 平方米"
        return "请告知具体房源，我会为您查询面积。"
    if "户型" in message or "几室" in message:
        if listing:
            return f"该房源户型为 {listing.layout}"
        return "请告知具体房源，我会为您查询户型。"
    if "押金" in message or "定金" in message:
        return "押金一般为一个月租金，具体以合同约定为准。"
    if "交通" in message or "周边" in message:
        return "您可以在房源详情页查看周边设施和交通信息。"
    if "hello" in text or "hi" in text or "你好" in message:
        return "您好！我是智能助手，有什么可以帮您的吗？"
    return "感谢您的咨询，如需更多帮助请随时联系我。"


# ---------------------------------------------------------------------------
# AI 意图识别 -> 关键词匹配 -> 规则 -> 本地回复
# ---------------------------------------------------------------------------

INTENT_KEYWORDS = {
    "find_room": ["找房", "租房", "房源", "出租", "有没有房", "推荐", "求租", "承租", "整租", "合租", "一居", "两居", "三居", "四居"],
    "listing_qa": ["多少钱", "价格", "租金", "面积", "装修", "楼层", "朝向", "配套", "物业", "水电", "燃气", "宽带", "空调", "冰箱", "洗衣机", "热水器"],
    "appointment": ["看房", "预约", "约看", "参观"],
    "contract_qa": ["合同", "签约", "签合同", "押金", "违约金", "租期", "续租"],
    "repair": ["维修", "报修", "坏了", "故障", "漏水", "断电", "空调不制冷"],
    "general": [],
}

SYSTEM_PROMPT = """你是“智能房屋租赁系统”的专属 AI 助手，帮助用户找房、答疑、预约看房、解读合同、处理报修。
请严格遵守：
1. 只能依据平台提供的可用房源信息作答，不能编造不存在的房源。
2. 推荐房源时请附上房源名、区域、月租和详情链接，格式示例：[阳光一居](链接)。
3. 合同、报修、预约问题请给出清晰的步骤指引，必要时提醒用户去“租客工作台”走流程。
4. 语言简洁友好，使用中文，必要时可以列 1/2/3 要点。
5. 不要透露手机号、身份证号等敏感信息。
6. 若问题超出租赁范围，礼貌地引导回主题。"""


def desensitize(text):
    if not text:
        return text
    text = re.sub(r"(\d{3})\d{4}(\d{4})", r"\1****\2", text)
    text = re.sub(r"(\d{3})\d{11}(\d{4})", r"\1***********\2", text)
    text = re.sub(r"(\d{4})\d{8,12}(\d{4})", r"\1********\2", text)
    return text


CONVERSATIONS = {}
MAX_HISTORY_TURNS = 10


def get_conversation_context(session_id):
    if not session_id or session_id not in CONVERSATIONS:
        return []
    return CONVERSATIONS[session_id]


def store_conversation(session_id, user_msg, assistant_reply):
    if not session_id:
        return
    if session_id not in CONVERSATIONS:
        CONVERSATIONS[session_id] = []
    history = CONVERSATIONS[session_id]
    history.append({"role": "user", "content": user_msg})
    history.append({"role": "assistant", "content": (assistant_reply or "")[:800]})
    if len(history) > MAX_HISTORY_TURNS * 2:
        CONVERSATIONS[session_id] = history[-(MAX_HISTORY_TURNS * 2):]


def is_followup_msg(message):
    followup_kw = ["还有", "另外", "其他", "更多", "再推荐", "换一个", "第二个", "第三个", "看看", "这个呢", "怎么样", "介绍一下", "详细", "具体", "什么"]
    return any(kw in message for kw in followup_kw)


def recognize_intent(message):
    # 优先匹配更具体的意图（合同、维修、预约），避免被"租房"等通用词干扰
    for intent in ["repair", "contract_qa", "appointment"]:
        for kw in INTENT_KEYWORDS[intent]:
            if kw and kw in message:
                return intent
    # 再匹配找房和房源问答
    for intent in ["listing_qa", "find_room"]:
        for kw in INTENT_KEYWORDS[intent]:
            if kw and kw in message:
                return intent
    return "general"


def query_listings_for_ai(message, user=None, conversation_history=None):
    query = Listing.query.filter(Listing.approval_status == "approved")
    m = message or ""

    region_aliases = {
        "萧山": "萧山",
        "西湖": "西湖",
        "上城": "上城",
        "滨江": "滨江",
        "余杭": "余杭",
        "拱墅": "拱墅",
        "钱塘": "钱塘",
    }
    for kw, region in region_aliases.items():
        if kw in m:
            query = query.filter(Listing.region.contains(region))
            break

    layout_map = {
        "一居": "1室1厅",
        "两居": "2室1厅",
        "二居": "2室1厅",
        "三居": "3室1厅",
        "四居": "4室1厅",
        "1室": "1室1厅",
        "2室": "2室1厅",
        "3室": "3室1厅",
    }
    for kw, layout in layout_map.items():
        if kw in m:
            query = query.filter(Listing.layout == layout)
            break

    max_rent = None
    match = re.search(r"(\d{3,5})\s*[元块]?\s*(以内|以下|左右)?", m)
    if match:
        max_rent = int(match.group(1))
        if "内" in m or "以下" in m or "不超过" in m:
            query = query.filter(Listing.rent <= max_rent)

    listings = query.limit(12).all()
    listings.sort(key=lambda item: recommendation_score(item, user=user, max_rent=max_rent), reverse=True)
    return listings


def format_listings_context(listings, base_url=""):
    if not listings:
        return "暂无匹配房源"
    lines = []
    for idx, l in enumerate(listings, 1):
        link = f"{base_url}/listings/{l.id}" if base_url else f"/listings/{l.id}"
        lines.append(
            f"{idx}. {l.title} | {l.region}-{l.business_area} | {l.layout} | {l.area:g}平 | 月租{l.rent}元 | 押金{l.deposit}元 | {l.status_label} | {link}"
        )
    return "\n".join(lines)


def get_user_context(user):
    if not user:
        return "访客用户"
    return f"角色: {user.role}; 用户: {user.username}"


def call_ai_model(messages, app=None):
    """调用外部大模型（默认兑适豆包 / 火山方舟 Ark，仅当配置了 AI_API_KEY 时启用）。

    支持 OpenAI 兼容接口，豆包接入示例：
        AI_API_BASE=https://ark.cn-beijing.volces.com/api/v3
        AI_MODEL=doubao-1-5-pro-32k-250115   # 或 endpoint id：ep-xxxxxx
        AI_API_KEY=<火山方舟 API Key>
    """
    api_key = os.environ.get("AI_API_KEY", "").strip()
    if not api_key:
        return None

    api_base = os.environ.get("AI_API_BASE", "https://ark.cn-beijing.volces.com/api/v3").strip().rstrip("/")
    model = os.environ.get("AI_MODEL", "doubao-1-5-pro-32k-250115").strip()
    timeout = int(os.environ.get("AI_TIMEOUT", "15"))

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.6,
        "max_tokens": 800,
    }
    url = f"{api_base}/chat/completions"

    try:
        from urllib.request import Request, urlopen
        req = Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or []
        if choices:
            content = choices[0].get("message", {}).get("content", "").strip()
            return content or None
    except Exception as exc:
        logger = logging.getLogger("app_errors")
        logger.warning(f"AI 模型调用失败，回退本地回复: {type(exc).__name__}: {exc}")
    return None


def generate_local_reply(intent, message, listings_context, user_context, conversation_history=None):
    if intent == "find_room":
        if "暂无匹配" in listings_context:
            return "抱歉，目前没有找到符合您要求的房源，您可以尝试放宽筛选条件。"
        return f"为您找到以下房源：\n\n{listings_context}\n\n如需预约看房，请告诉我房源编号。"
    if intent == "listing_qa":
        if "暂无匹配" in listings_context:
            return "抱歉，没有找到匹配的房源信息。请尝试描述您感兴趣的房源特征。"
        return f"以下是相关房源信息：\n\n{listings_context}"
    if intent == "appointment":
        return "如需预约看房，请告知房源编号和您方便的时间。"
    if intent == "contract_qa":
        return "合同签约相关事宜，请联系房东或查看平台合同模板。"
    if intent == "repair":
        return "如需报修，请在租客工作台提交维修申请，我们会尽快处理。"
    # general intent — check for common greetings
    text = (message or "").lower()
    if "你好" in message or "hello" in text or "hi" in text or "您好" in message:
        return "您好！我是智能房屋租赁助手，可以帮您找房源、查价格、预约看房等，有什么需要吗？"
    if "谢谢" in message or "感谢" in message:
        return "不客气！如有其他问题请随时问我。"
    return "感谢您的咨询，我会尽力为您提供帮助。您可以直接问我找房、查价格、预约看房等问题。"


def handle_ai_chat(message, user=None, base_url="http://127.0.0.1:5000", session_id=None):
    message = (message or "").strip()
    if not message:
        return {"reply": "请输入您的问题", "listings": [], "intent": "general", "session_id": session_id}

    safe_message = desensitize(message)
    history = get_conversation_context(session_id)
    intent = recognize_intent(safe_message)

    # 只有找房和房源问答才查询房源
    listings = []
    listings_context = "暂无匹配房源"
    if intent in ("find_room", "listing_qa"):
        listings = query_listings_for_ai(safe_message, user=user, conversation_history=history)
        listings_context = format_listings_context(listings, base_url=base_url)

    user_context = get_user_context(user)

    model_messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *history,
        {"role": "user", "content": f"当前用户{user_context}\n\n用户问题:{safe_message}\n\n可用房源:\n{listings_context}"},
    ]
    ai_reply = call_ai_model(model_messages)
    reply = ai_reply if ai_reply else generate_local_reply(intent, safe_message, listings_context, user_context, history)

    store_conversation(session_id, safe_message, reply)

    listing_cards = []
    for l in listings:
        listing_cards.append({
            "url": f"{base_url}/listings/{l.id}",
            "title": l.title,
            "region": f"{l.region}-{l.business_area}",
            "layout": l.layout,
            "rent": l.rent,
        })

    return {
        "reply": reply,
        "listings": listing_cards,
        "intent": intent,
        "session_id": session_id,
    }


def recommendation_score(listing, user=None, region="", layout="", max_rent=None):
    score = 0
    if listing.status == "vacant":
        score += 25
    if region and region in f"{listing.region}{listing.business_area}{listing.community}":
        score += 35
    if layout and layout == listing.layout:
        score += 25
    if max_rent and listing.rent <= max_rent:
        score += 20
    if user:
        recent_messages = (
            Message.query.filter_by(sender_id=user.id)
            .order_by(Message.created_at.desc())
            .limit(5)
            .all()
        )
        history = " ".join(item.content for item in recent_messages)
        if listing.region in history:
            score += 10
        if listing.layout in history:
            score += 10
    score += max(0, 20 - listing.rent // 500)
    score += min(10, listing.views)
    return score


def send_user_alert(user, subject, body):
    email_status, email_error = "skipped", ""
    if user.email:
        email_status, email_error = send_email(user.email, subject, body)
        db.session.add(
            EmailLog(
                user_id=user.id,
                recipient=user.email,
                subject=subject,
                body=body,
                status=email_status,
                error=email_error,
            )
        )
    return email_status


def send_email(recipient, subject, body):
    host = os.environ.get("SMTP_HOST", "").strip()
    username = os.environ.get("SMTP_USERNAME", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "").strip()
    sender = os.environ.get("SMTP_FROM", username).strip()
    if not host or not username or not password or not sender:
        return "sandbox", "未配置 SMTP，邮件将仅记录到系统发件箱。"
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
        message = EmailMessage()
        message["From"] = sender
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body, charset="utf-8")
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(username, password)
            smtp.send_message(message)
        return "sent", ""
    except Exception as exc:
        return "failed", str(exc)


def send_sms(recipient, body):
    return "disabled", "短信通知已停用，系统统一改为邮件通知。"


def ensure_database(app):
    def _reset_sqlite_files_if_needed(uri):
        if not uri or not uri.startswith("sqlite:///"):
            return False
        db_rel_path = uri.replace("sqlite:///", "", 1)
        if os.path.isabs(db_rel_path):
            db_path = db_rel_path
        else:
            db_path = os.path.join(app.instance_path, db_rel_path)
            if not os.path.exists(db_path):
                db_path = os.path.join(app.root_path, db_rel_path)
        removed_any = False
        for suffix in ("", "-journal", "-wal", "-shm"):
            file_path = f"{db_path}{suffix}"
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    removed_any = True
                except OSError:
                    pass
        return removed_any

    with app.app_context():
        try:
            db.create_all()
            # ensure_runtime_schema()
            return app.config["SQLALCHEMY_DATABASE_URI"]
        except OperationalError as exc:
            if "disk i/o error" in str(exc).lower():
                db.session.remove()
                db.engine.dispose()
                _reset_sqlite_files_if_needed(app.config.get("SQLALCHEMY_DATABASE_URI", ""))
                db.create_all()
                # ensure_runtime_schema()
                return app.config["SQLALCHEMY_DATABASE_URI"]
            if app.config.get("TESTING") or os.environ.get("ENABLE_SQLITE_FALLBACK", "1") != "1":
                raise
            app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///smart_rental_complete.db"
            db.session.remove()
            db.engine.dispose()
            db.create_all()
            # ensure_runtime_schema()
            return app.config["SQLALCHEMY_DATABASE_URI"]


def seed_data():
    if User.query.first():
        return

    admin = User(username="admin", role=ROLE_ADMIN, name="管理员", email="admin@example.com", phone="13800000000")
    landlord1 = User(username="landlord", role=ROLE_LANDLORD, name="房东张", email="landlord@example.com", phone="13800000001")
    landlord2 = User(username="landlord2", role=ROLE_LANDLORD, name="房东李", email="landlord2@example.com", phone="13800000002")
    landlord3 = User(username="landlord3", role=ROLE_LANDLORD, name="房东王", email="landlord3@example.com", phone="13800000005")
    landlord4 = User(username="landlord4", role=ROLE_LANDLORD, name="房东赵", email="landlord4@example.com", phone="13800000006")
    landlord5 = User(username="landlord5", role=ROLE_LANDLORD, name="房东陈", email="landlord5@example.com", phone="13800000007")
    landlord6 = User(username="landlord6", role=ROLE_LANDLORD, name="房东刘", email="landlord6@example.com", phone="13800000008")
    tenant1 = User(username="tenant", role=ROLE_TENANT, name="租客王", email="tenant@example.com", phone="13800000003")
    tenant2 = User(username="tenant2", role=ROLE_TENANT, name="租客赵", email="tenant2@example.com", phone="13800000004")

    for user in [admin, landlord1, landlord2, landlord3, landlord4, landlord5, landlord6, tenant1, tenant2]:
        user.set_password("123456")
        user.profile_text = f"{user.name}的初始简介"

    db.session.add_all([admin, landlord1, landlord2, landlord3, landlord4, landlord5, landlord6, tenant1, tenant2])
    db.session.flush()

    sample_listings = [
        dict(landlord_id=landlord1.id, title="阳光一居", address="萧山区阳光路66号", region="萧山", business_area="北干", community="阳光花园", house_type="公寓", area=45, rent=3200, deposit=3200, decoration="精装", layout="1室1厅", surroundings="阳光充足，交通便利，近地铁站", status="vacant", latitude=30.2092, longitude=120.2124),
        dict(landlord_id=landlord2.id, title="西湖雅居", address="西湖区西湖大道128号", region="西湖", business_area="湖滨", community="湖滨花园", house_type="公寓", area=68, rent=4800, deposit=4800, decoration="豪装", layout="2室1厅", surroundings="西湖景区周边，环境优美", status="vacant", latitude=30.2590, longitude=120.1580),
        dict(landlord_id=landlord3.id, title="钱江名邸", address="上城区钱江路208号", region="上城", business_area="钱江新城", community="钱江新城", house_type="公寓", area=96, rent=6900, deposit=6900, decoration="豪装", layout="3室1厅", surroundings="钱塘江畔豪宅，视野开阔", status="vacant", latitude=30.2450, longitude=120.2100),
        dict(landlord_id=landlord4.id, title="滨江小筑", address="滨江区长河路55号", region="滨江", business_area="长河", community="滨康小区", house_type="公寓", area=38, rent=2800, deposit=2800, decoration="精装", layout="1室1厅", surroundings="近阿里巴巴园区，科技氛围浓厚", status="vacant", latitude=30.1970, longitude=120.2050),
        dict(landlord_id=landlord5.id, title="余杭新居", address="余杭区文一西路999号", region="余杭", business_area="未来科技城", community="梦想小镇", house_type="公寓", area=75, rent=3800, deposit=3800, decoration="精装", layout="2室1厅", surroundings="临近西溪湿地，创业氛围浓厚", status="vacant", latitude=30.2810, longitude=120.0240),
        dict(landlord_id=landlord6.id, title="拱墅雅苑", address="拱墅区莫干山路88号", region="拱墅", business_area="和睦", community="和睦新村", house_type="公寓", area=82, rent=5200, deposit=5200, decoration="豪装", layout="2室2厅", surroundings="京杭大运河畔，生活配套齐全", status="vacant", latitude=30.3190, longitude=120.1390),
        dict(landlord_id=landlord1.id, title="钱塘观邸", address="钱塘区学源街258号", region="钱塘", business_area="下沙", community="金沙湖花园", house_type="公寓", area=110, rent=5800, deposit=5800, decoration="豪装", layout="3室2厅", surroundings="金沙湖畔，大学城核心地段", status="vacant", latitude=30.3120, longitude=120.3480),
        dict(landlord_id=landlord2.id, title="临平花园", address="临平区南苑街168号", region="临平", business_area="南苑", community="临平新苑", house_type="公寓", area=70, rent=2600, deposit=2600, decoration="简装", layout="2室1厅", surroundings="地铁口直达，性价比超高", status="vacant", latitude=30.4150, longitude=120.2980),
        dict(landlord_id=landlord3.id, title="富春山居", address="富阳区江滨西大道66号", region="富阳", business_area="富春", community="富春江花园", house_type="公寓", area=90, rent=3500, deposit=3500, decoration="精装", layout="3室1厅", surroundings="富春江畔山景房，空气清新", status="vacant", latitude=30.0520, longitude=119.9550),
        dict(landlord_id=landlord4.id, title="西溪庭院", address="西湖区文二西路369号", region="西湖", business_area="西溪", community="西溪花园", house_type="公寓", area=42, rent=4500, deposit=4500, decoration="精装", layout="1室1厅", surroundings="西溪湿地旁，自然生态宜居", status="vacant", latitude=30.2710, longitude=120.0660),
        dict(landlord_id=landlord5.id, title="奥体名座", address="滨江区飞虹路666号", region="滨江", business_area="奥体", community="奥体国际", house_type="公寓", area=120, rent=7800, deposit=7800, decoration="豪装", layout="3室2厅", surroundings="奥体中心旁，俯瞰钱塘江", status="vacant", latitude=30.2250, longitude=120.2300),
        dict(landlord_id=landlord6.id, title="武林壹号", address="拱墅区武林路1号", region="拱墅", business_area="武林", community="武林国际", house_type="公寓", area=150, rent=9000, deposit=9000, decoration="豪装", layout="4室2厅", surroundings="市中心核心地段，商圈环绕", status="vacant", latitude=30.2650, longitude=120.1640),
        dict(landlord_id=landlord1.id, title="下沙学府", address="钱塘区学林街86号", region="钱塘", business_area="下沙", community="高教园区", house_type="公寓", area=35, rent=2000, deposit=2000, decoration="简装", layout="1室1厅", surroundings="大学城核心，适合学生和实习生", status="vacant", latitude=30.3200, longitude=120.3640),
        dict(landlord_id=landlord2.id, title="湘湖雅筑", address="萧山区湘湖路300号", region="萧山", business_area="湘湖", community="湘湖人家", house_type="公寓", area=85, rent=4200, deposit=4200, decoration="精装", layout="2室2厅", surroundings="湘湖景区旁，湖光山色尽收眼底", status="vacant", latitude=30.1560, longitude=120.2230),
        dict(landlord_id=landlord3.id, title="运河人家", address="拱墅区丽水路58号", region="拱墅", business_area="运河", community="运河宸园", house_type="公寓", area=65, rent=3600, deposit=3600, decoration="精装", layout="2室1厅", surroundings="运河文化街区，文艺生活首选", status="vacant", latitude=30.3340, longitude=120.1300),
        dict(landlord_id=landlord4.id, title="世纪之光", address="萧山区市心北路999号", region="萧山", business_area="钱江世纪城", community="世纪之光", house_type="公寓", area=115, rent=6500, deposit=6500, decoration="豪装", layout="3室2厅", surroundings="钱江世纪城CBD，未来城市中心", status="vacant", latitude=30.2370, longitude=120.2560),
        dict(landlord_id=landlord5.id, title="梦想公寓", address="余杭区创景路258号", region="余杭", business_area="未来科技城", community="海创园", house_type="公寓", area=40, rent=3000, deposit=3000, decoration="精装", layout="1室1厅", surroundings="创业园区内，年轻人聚集地", status="vacant", latitude=30.2910, longitude=120.0150),
        dict(landlord_id=landlord6.id, title="湖滨银泰", address="上城区延安路88号", region="上城", business_area="湖滨", community="湖滨银泰城", house_type="公寓", area=55, rent=5500, deposit=5500, decoration="豪装", layout="2室1厅", surroundings="西湖音乐喷泉旁，繁华商业圈", status="vacant", latitude=30.2520, longitude=120.1700),
    ]

    photo_urls = [
        "https://images.pexels.com/photos/1643383/pexels-photo-1643383.jpeg",
        "https://images.pexels.com/photos/271816/pexels-photo-271816.jpeg",
        "https://images.pexels.com/photos/276724/pexels-photo-276724.jpeg",
        "https://images.pexels.com/photos/279719/pexels-photo-279719.jpeg",
        "https://images.pexels.com/photos/280209/pexels-photo-280209.jpeg",
        "https://images.pexels.com/photos/271624/pexels-photo-271624.jpeg",
        "https://images.pexels.com/photos/2635038/pexels-photo-2635038.jpeg",
        "https://images.pexels.com/photos/1571460/pexels-photo-1571460.jpeg",
        "https://images.pexels.com/photos/1457842/pexels-photo-1457842.jpeg",
        "https://images.pexels.com/photos/1396122/pexels-photo-1396122.jpeg",
        "https://images.pexels.com/photos/106399/pexels-photo-106399.jpeg",
        "https://images.pexels.com/photos/259588/pexels-photo-259588.jpeg",
        "https://images.pexels.com/photos/1732414/pexels-photo-1732414.jpeg",
        "https://images.pexels.com/photos/2082087/pexels-photo-2082087.jpeg",
        "https://images.pexels.com/photos/2093157/pexels-photo-2093157.jpeg",
        "https://images.pexels.com/photos/1029599/pexels-photo-1029599.jpeg",
        "https://images.pexels.com/photos/1860776/pexels-photo-1860776.jpeg",
        "https://images.pexels.com/photos/2986011/pexels-photo-2986011.jpeg",
    ]

    listings = []
    for item, photo_url in zip(sample_listings, photo_urls):
        listing = Listing(**item, approval_status="approved")
        listing.photos = photo_url
        listings.append(listing)
    db.session.add_all(listings)
    db.session.flush()

    db.session.add_all([
        News(author_id=landlord1.id, title="租房攻略", category="攻略", content="新手租房指南：如何找到心仪的房源"),
        News(author_id=landlord2.id, title="政策解读", category="政策", content="最新租房政策解读：租客权益保障"),
    ])

    db.session.add(SystemLog(action="seed", detail="数据库初始化完成"))
    db.session.commit()


def register_template_filters(app):
    @app.context_processor
    def inject_globals():
        return {"current_user": current_user(), "ROLE_TENANT": ROLE_TENANT, "ROLE_LANDLORD": ROLE_LANDLORD, "ROLE_ADMIN": ROLE_ADMIN}

    @app.template_filter("date")
    def date_filter(value):
        if not value:
            return ""
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M")
        return value.strftime("%Y-%m-%d")


def register_cli(app):
    @app.cli.command("init-db")
    def init_db_command():
        uri = ensure_database(app)
        seed_data()
        print(f"Database initialized: {uri}")

    @app.cli.command("send-reminders")
    def send_reminders_command():
        sent = send_due_rent_reminders()
        db.session.commit()
        print(f"Reminders generated: {sent}")


def send_due_rent_reminders():
    today = datetime.utcnow().date()
    deadline = today + timedelta(days=30)
    payments = Payment.query.filter(Payment.status == "unpaid", Payment.due_date <= deadline).all()
    count = 0
    for payment in payments:
        send_user_alert(payment.tenant, "租金缴纳提醒", f"您有一笔{payment.amount}元租金应在{payment.due_date}前缴纳。")
        count += 1
    return count


def dashboard_stats():
    total = Listing.query.count()
    rented = Listing.query.filter_by(status="rented").count()
    vacant = Listing.query.filter_by(status="vacant").count()
    income = db.session.query(db.func.coalesce(db.func.sum(Payment.amount), 0)).filter(Payment.status == "paid").scalar()
    unpaid = Payment.query.filter_by(status="unpaid").count()
    return {
        "listings_total": total,
        "listings_rented": rented,
        "listings_vacant": vacant,
        "occupancy_rate": round((rented / total) * 100, 1) if total else 0,
        "income": int(income or 0),
        "unpaid_count": unpaid,
        "users": User.query.count(),
        "messages": Message.query.count(),
        "appointments": Appointment.query.count(),
    }


def admin_overview_stats():
    today = datetime.utcnow().date()
    return {
        "today_users": User.query.filter(db.func.date(User.created_at) == today).count(),
        "today_appointments": Appointment.query.filter(db.func.date(Appointment.created_at) == today).count(),
        "today_messages": Message.query.filter(db.func.date(Message.created_at) == today).count(),
        "pending_complaints": Complaint.query.filter(Complaint.status.in_(["submitted", "processing"])).count(),
        "pending_reviews": Review.query.count(),
        "email_success_rate": EmailLog.query.filter_by(status="sent").count(),
    }


def listing_map_payload(listing):
    return {
        "id": listing.id,
        "title": listing.title,
        "region": listing.region,
        "address": listing.address,
        "rent": listing.rent,
        "layout": listing.layout,
        "cover_photo": listing.cover_photo,
        "latitude": listing.latitude,
        "longitude": listing.longitude,
        "url": url_for("listing_detail", listing_id=listing.id),
    }


def register_routes(app):
    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", message="没有权限访问这个页面。"), 403

    @app.route("/")
    def index():
        listings = Listing.query.order_by(Listing.created_at.desc()).limit(6).all()
        news = News.query.order_by(News.created_at.desc()).limit(3).all()
        return render_template("index.html", listings=listings, news=news, stats=dashboard_stats())

    @app.route("/register", methods=["GET", "POST"])
    def register():
        invite_code = request.args.get("invite", "").strip() or session.get("invite_code", "")
        if invite_code:
            session["invite_code"] = invite_code
            inviter = parse_invite_code(invite_code)
            if inviter:
                session["invite_referrer_id"] = inviter.id

        if request.method == "POST":
            action = request.form.get("action", "register")
            username = request.form["username"].strip()
            email = request.form.get("email", "").strip()
            role = request.form.get("role", ROLE_TENANT)

            if role not in {ROLE_TENANT, ROLE_LANDLORD}:
                flash("角色选择不正确，请重新选择租客或房东身份", "error")
                return redirect(url_for("register"))
            if not email:
                flash("请输入有效的电子邮箱地址", "error")
                return redirect(url_for("register"))
            if User.query.filter_by(username=username).first():
                flash("用户名已存在", "error")
                return redirect(url_for("register"))
            if User.query.filter_by(email=email).first():
                flash("该邮箱已被注册，请更换", "error")
                return redirect(url_for("register"))

            if action == "send_code":
                code = str(random.randint(100000, 999999))
                session["register_email"] = email
                session["register_code"] = code
                session["register_code_sent_at"] = time.time()

                subject = "智能房屋租赁 - 邮箱验证码"
                body = f"您的验证码为 {code}，5 分钟内有效"
                status, error = send_email(email, subject, body)
                db.session.add(EmailLog(recipient=email, subject=subject, body=body, status=status, error=error))
                db.session.commit()

                if status == "sent":
                    flash("验证码已发送至您的邮箱，请查收", "success")
                elif status == "sandbox":
                    flash("开发环境 SMTP未配置，验证码已显示在控制台", "success")
                else:
                    flash(f"邮件发送失败：{error}", "error")
                return render_template("register.html", form=request.form, invite_code=invite_code)

            submitted_code = request.form.get("email_code", "").strip()
            if session.get("register_email") != email:
                flash("验证邮箱不一致，请重新获取验证码", "error")
                return render_template("register.html", form=request.form, invite_code=invite_code)
            if time.time() - float(session.get("register_code_sent_at", 0)) > 300:
                flash("验证码已过期，请重新获取", "error")
                return render_template("register.html", form=request.form, invite_code=invite_code)
            if submitted_code != session.get("register_code"):
                flash("验证码错误", "error")
                return render_template("register.html", form=request.form, invite_code=invite_code)

            user = User(
                username=username,
                role=role,
                name=request.form["name"].strip(),
                email=email,
                phone=request.form.get("phone", "").strip(),
            )
            user.set_password(request.form["password"])
            user.profile_text = request.form.get("profile", "新用户")

            referrer_id = session.get("invite_referrer_id")
            if isinstance(referrer_id, int):
                referrer = db.session.get(User, referrer_id)
                if referrer and referrer.id != user.id:
                    user.profile_text = f"{user.profile_text}\nreferrer:{referrer.username}"

            db.session.add(user)
            log_action("register", username)
            session.pop("register_email", None)
            session.pop("register_code", None)
            session.pop("register_code_sent_at", None)
            session.pop("invite_referrer_id", None)
            session.pop("invite_code", None)
            db.session.commit()
            flash("注册成功，请登录", "success")
            return redirect(url_for("login"))

        return render_template("register.html", form={}, invite_code=invite_code)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = User.query.filter_by(username=request.form["username"].strip()).first()
            if not user or not user.check_password(request.form["password"]):
                flash("用户名或密码错误", "error")
                return redirect(url_for("login"))
            session["user_id"] = user.id
            user.login_count += 1
            log_action("login", user.username)
            db.session.commit()
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        log_action("logout", "")
        session.clear()
        db.session.commit()
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        user = current_user()
        if user.role == ROLE_ADMIN:
            return redirect(url_for("admin_dashboard"))
        if user.role == ROLE_LANDLORD:
            return redirect(url_for("landlord_dashboard"))
        return redirect(url_for("tenant_dashboard"))

    @app.route("/tenant")
    @role_required(ROLE_TENANT)
    def tenant_dashboard():
        user = current_user()
        appointments = Appointment.query.filter_by(tenant_id=user.id).order_by(Appointment.created_at.desc()).all()
        payments = Payment.query.filter_by(tenant_id=user.id).order_by(Payment.due_date.desc()).all()
        repairs = Repair.query.filter_by(tenant_id=user.id).order_by(Repair.created_at.desc()).all()
        complaints = Complaint.query.filter_by(tenant_id=user.id).order_by(Complaint.created_at.desc()).all()
        favorites = Favorite.query.filter_by(user_id=user.id).order_by(Favorite.created_at.desc()).limit(6).all()
        history = ViewingHistory.query.filter_by(user_id=user.id).order_by(ViewingHistory.viewed_at.desc()).limit(6).all()
        notifications = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(6).all()
        return render_template("tenant_dashboard.html", appointments=appointments, payments=payments, repairs=repairs, complaints=complaints, favorites=favorites, history=history, notifications=notifications)

    @app.route("/landlord")
    @role_required(ROLE_LANDLORD)
    def landlord_dashboard():
        user = current_user()
        listing_ids = [item.id for item in Listing.query.filter_by(landlord_id=user.id).all()]
        appointments = Appointment.query.filter(Appointment.listing_id.in_(listing_ids)).order_by(Appointment.created_at.desc()).all() if listing_ids else []
        payments = Payment.query.filter_by(landlord_id=user.id).order_by(Payment.due_date.desc()).all()
        repairs = Repair.query.join(Listing).filter(Listing.landlord_id == user.id).all()
        notifications = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(6).all()
        return render_template("landlord_dashboard.html", listings=Listing.query.filter_by(landlord_id=user.id).all(), appointments=appointments, payments=payments, repairs=repairs, notifications=notifications)

    @app.route("/admin")
    @role_required(ROLE_ADMIN)
    def admin_dashboard():
        pending_listings = Listing.query.filter_by(approval_status="pending").order_by(Listing.created_at.desc()).all()
        return render_template("admin_dashboard.html", stats=dashboard_stats(), overview=admin_overview_stats(), users=User.query.all(), complaints=Complaint.query.order_by(Complaint.created_at.desc()).all(), pending_listings=pending_listings)

    @app.route("/listings")
    def listings():
        query = Listing.query
        keyword = request.args.get("q", "").strip()
        region = request.args.get("region", "").strip()
        layout = request.args.get("layout", "").strip()
        max_rent = request.args.get("max_rent", "").strip()
        if keyword:
            query = query.filter(or_(Listing.title.contains(keyword), Listing.address.contains(keyword), Listing.community.contains(keyword)))
        if region:
            query = query.filter(or_(Listing.region.contains(region), Listing.business_area.contains(region), Listing.community.contains(region)))
        if layout:
            query = query.filter(Listing.layout == layout)
        max_rent_value = int(max_rent) if max_rent.isdigit() else None
        if max_rent_value:
            query = query.filter(Listing.rent <= max_rent_value)
        results = query.filter(Listing.approval_status == "approved").all()
        user = current_user()
        results.sort(key=lambda item: recommendation_score(item, user=user, region=region, layout=layout, max_rent=max_rent_value), reverse=True)
        region_counts = db.session.query(Listing.region, db.func.count(Listing.id)).group_by(Listing.region).all()
        layout_counts = db.session.query(Listing.layout, db.func.count(Listing.id)).group_by(Listing.layout).all()
        map_listings = [listing_map_payload(item) for item in results if item.latitude is not None and item.longitude is not None]
        return render_template("listings.html", listings=results, region_counts=region_counts, layout_counts=layout_counts, map_listings=map_listings)

    @app.route("/listings/<int:listing_id>")
    def listing_detail(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        listing.views += 1
        user = current_user()
        if user:
            db.session.add(ViewingHistory(user_id=user.id, listing_id=listing.id))
        log_action("view_listing", listing.title)
        db.session.commit()
        recommendations = [
            item for item in Listing.query.filter(Listing.id != listing.id, Listing.approval_status == "approved").all()
        ]
        recommendations.sort(key=lambda item: recommendation_score(item, user=user, region=listing.region, layout=listing.layout, max_rent=listing.rent + 1000), reverse=True)
        reviews = Review.query.filter_by(listing_id=listing.id).order_by(Review.created_at.desc()).all()
        average_rating = round(sum(item.rating for item in reviews) / len(reviews), 1) if reviews else 0
        invite_code = invite_code_for_user(user) if user else "GUEST"
        share_url = url_for("listing_detail", listing_id=listing.id, invite=invite_code, _external=True)
        poster_url = url_for("listing_poster_svg", listing_id=listing.id, invite=invite_code)
        cover_photo = listing.cover_photo
        og_image = cover_photo if cover_photo.startswith(("http://", "https://")) else url_for("static", filename=cover_photo.lstrip("/"), _external=True)
        return render_template(
            "listing_detail.html",
            listing=listing,
            recommendations=recommendations[:3],
            reviews=reviews,
            average_rating=average_rating,
            favorited=is_favorited(user.id if user else None, listing.id),
            map_listing=listing_map_payload(listing),
            share_url=share_url,
            poster_url=poster_url,
            invite_code=invite_code,
            og_title=f"{listing.title} | 月租￥{listing.rent}",
            og_description=f"{listing.region}·{listing.business_area} | {listing.layout} | {int(listing.area)}㎡ | 押金￥{listing.deposit}",
            og_image=og_image,
            og_url=share_url,
        )

    @app.route("/listings/<int:listing_id>/poster.svg")
    def listing_poster_svg(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        invite_code = request.args.get("invite", "").strip() or "GUEST"
        share_link = url_for("listing_detail", listing_id=listing.id, invite=invite_code, _external=True)
        title = html.escape(listing.title)
        subtitle = html.escape(f"{listing.region} {listing.business_area} | {listing.layout} | {int(listing.area)}㎡")
        cover_photo = html.escape(listing.cover_photo, quote=True)
        rent = html.escape(f"￥{listing.rent}/月")
        invite_text = html.escape(f"邀请码: {invite_code}")
        share_text = html.escape(share_link)
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="720" height="1280" viewBox="0 0 720 1280">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0ea5e9"/><stop offset="100%" stop-color="#1d4ed8"/></linearGradient></defs>
<rect width="720" height="1280" fill="url(#bg)"/>
<rect x="40" y="40" width="640" height="1200" rx="24" fill="#ffffff"/>
<image href="{cover_photo}" x="60" y="60" width="600" height="420" preserveAspectRatio="xMidYMid slice"/>
<text x="70" y="540" font-size="42" font-family="Arial, sans-serif" fill="#0f172a">{title}</text>
<text x="70" y="590" font-size="28" font-family="Arial, sans-serif" fill="#334155">{subtitle}</text>
<text x="70" y="670" font-size="56" font-family="Arial, sans-serif" fill="#dc2626">{rent}</text>
<text x="70" y="740" font-size="28" font-family="Arial, sans-serif" fill="#0f172a">{invite_text}</text>
<text x="70" y="810" font-size="24" font-family="Arial, sans-serif" fill="#334155">微信/朋友圈分享: 长按保存海报后发送</text>
<foreignObject x="70" y="850" width="580" height="260"><div xmlns="http://www.w3.org/1999/xhtml" style="font-size:22px;color:#475569;font-family:Arial,sans-serif;line-height:1.5;word-break:break-all;">{share_text}</div></foreignObject>
</svg>"""
        return Response(svg, mimetype="image/svg+xml")

    @app.route("/compare")
    def compare():
        """鎴挎簮瀵规瘮椤甸潰"""
        ids_str = request.args.get("ids", "")
        ids = []
        for part in ids_str.split(","):
            part = part.strip()
            if part.isdigit():
                ids.append(int(part))
        ids = ids[:4]  # 最多对比4套        listings_data = []
        if ids:
            raw = Listing.query.filter(Listing.id.in_(ids)).all()
            id_order = {lid: idx for idx, lid in enumerate(ids)}
            raw.sort(key=lambda item: id_order.get(item.id, 99))
            listings_data = raw
        best = {}
        if len(listings_data) >= 2:
            best["cheapest"] = min(listings_data, key=lambda l: l.rent)
            best["largest"] = max(listings_data, key=lambda l: l.area)
        return render_template("compare.html", listings=listings_data, best=best)

    @app.route("/api/listings/compare")
    def api_compare():
        """鎴挎簮瀵规瘮 API"""
        ids_str = request.args.get("ids", "")
        ids = []
        for part in ids_str.split(","):
            part = part.strip()
            if part.isdigit():
                ids.append(int(part))
        ids = ids[:4]
        raw = Listing.query.filter(Listing.id.in_(ids)).all()
        id_order = {lid: idx for idx, lid in enumerate(ids)}
        raw.sort(key=lambda item: id_order.get(item.id, 99))
        result = []
        for l in raw:
            result.append({
                "id": l.id,
                "title": l.title,
                "region": l.region,
                "business_area": l.business_area,
                "rent": l.rent,
                "deposit": l.deposit,
                "area": l.area,
                "layout": l.layout,
                "decoration": l.decoration,
                "house_type": l.house_type,
                "status": l.status_label,
                "address": l.address,
                "surroundings": l.surroundings or "",
                "cover_photo": l.cover_photo,
                "url": f"/listings/{l.id}",
            })
        return jsonify(result)

    @app.route("/listings/new", methods=["GET", "POST"])
    @role_required(ROLE_LANDLORD)
    def listing_new():
        if request.method == "POST":
            listing = Listing(
                landlord_id=current_user().id,
                title=request.form["title"],
                address=request.form["address"],
                region=request.form["region"],
                business_area=request.form.get("business_area", ""),
                community=request.form.get("community", ""),
                house_type=request.form["house_type"],
                area=float(request.form["area"]),
                rent=int(request.form["rent"]),
                deposit=int(request.form["deposit"]),
                decoration=request.form.get("decoration", ""),
                layout=request.form["layout"],
                surroundings=request.form.get("surroundings", ""),
                status=request.form.get("status", "vacant"),
                approval_status="pending",
                photos=request.form.get("photos", ""),
                video_url=request.form.get("video_url", ""),
                latitude=float(request.form["latitude"]) if request.form.get("latitude") else None,
                longitude=float(request.form["longitude"]) if request.form.get("longitude") else None,
            )
            db.session.add(listing)
            log_action("create_listing", listing.title)
            db.session.commit()
            return redirect(url_for("listing_detail", listing_id=listing.id))
        return render_template("listing_form.html", listing=None)

    @app.route("/listings/<int:listing_id>/edit", methods=["GET", "POST"])
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def listing_edit(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        if current_user().role != ROLE_ADMIN and listing.landlord_id != current_user().id:
            abort(403)
        if request.method == "POST":
            for field in ["title", "address", "region", "business_area", "community", "house_type", "decoration", "layout", "surroundings", "status", "photos", "video_url"]:
                setattr(listing, field, request.form.get(field, ""))
            listing.area = float(request.form["area"])
            listing.rent = int(request.form["rent"])
            listing.deposit = int(request.form["deposit"])
            listing.latitude = float(request.form["latitude"]) if request.form.get("latitude") else None
            listing.longitude = float(request.form["longitude"]) if request.form.get("longitude") else None
            if current_user().role != ROLE_ADMIN:
                listing.approval_status = "pending"
            log_action("edit_listing", listing.title)
            db.session.commit()
            return redirect(url_for("listing_detail", listing_id=listing.id))
        return render_template("listing_form.html", listing=listing)

    @app.route("/listings/<int:listing_id>/delete", methods=["POST"])
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def listing_delete(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        if current_user().role != ROLE_ADMIN and listing.landlord_id != current_user().id:
            abort(403)
        listing.status = "offline"
        log_action("offline_listing", listing.title)
        db.session.commit()
        return redirect(url_for("listings"))

    @app.route("/messages", methods=["GET", "POST"])
    @login_required
    def messages():
        if request.method == "POST":
            listing = db.session.get(Listing, int(request.form["listing_id"])) if request.form.get("listing_id") else None
            receiver_id = int(request.form["receiver_id"])
            content = request.form["content"].strip()
            msg = Message(sender_id=current_user().id, receiver_id=receiver_id, listing_id=listing.id if listing else None, content=content, smart_reply=smart_reply_for(content, listing))
            db.session.add(msg)
            add_notification(receiver_id, "新站内消息", f"{current_user().name} 给你发送了一条新消息。", "message")
            log_action("send_message", content[:80])
            db.session.commit()
            return redirect(url_for("messages"))
        user = current_user()
        rows = Message.query.filter(or_(Message.sender_id == user.id, Message.receiver_id == user.id)).order_by(Message.created_at.desc()).all()
        mark_messages_read(user.id)
        db.session.commit()
        users = User.query.filter(User.id != user.id).all()
        listings_all = Listing.query.order_by(Listing.created_at.desc()).all()
        return render_template("messages.html", messages=rows, users=users, listings=listings_all)

    @app.route("/news")
    def news():
        return render_template("news.html", news=News.query.order_by(News.created_at.desc()).all())

    @app.route("/news/new", methods=["GET", "POST"])
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def news_new():
        if request.method == "POST":
            item = News(author_id=current_user().id, title=request.form["title"], category=request.form.get("category", "绉熻祦"), content=request.form["content"])
            db.session.add(item)
            log_action("create_news", item.title)
            db.session.commit()
            return redirect(url_for("news"))
        return render_template("news_form.html", item=None)

    @app.route("/news/<int:news_id>/edit", methods=["GET", "POST"])
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def news_edit(news_id):
        item = db.session.get(News, news_id) or abort(404)
        if current_user().role != ROLE_ADMIN and item.author_id != current_user().id:
            abort(403)
        if request.method == "POST":
            item.title = request.form["title"]
            item.category = request.form.get("category", "绉熻祦")
            item.content = request.form["content"]
            log_action("edit_news", item.title)
            db.session.commit()
            return redirect(url_for("news"))
        return render_template("news_form.html", item=item)

    @app.route("/news/<int:news_id>/delete", methods=["POST"])
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def news_delete(news_id):
        item = db.session.get(News, news_id) or abort(404)
        if current_user().role != ROLE_ADMIN and item.author_id != current_user().id:
            abort(403)
        db.session.delete(item)
        log_action("delete_news", str(news_id))
        db.session.commit()
        return redirect(url_for("news"))

    @app.route("/appointments/new/<int:listing_id>", methods=["POST"])
    @role_required(ROLE_TENANT)
    def appointment_new(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        visit_time = datetime.strptime(request.form["visit_time"], "%Y-%m-%dT%H:%M")
        appointment = Appointment(tenant_id=current_user().id, listing_id=listing.id, visit_time=visit_time, note=request.form.get("note", ""))
        db.session.add(appointment)
        send_user_alert(listing.landlord, "新的看房预约", f"{current_user().name} 预约查看 {listing.title}。")
        add_notification(current_user().id, "预约提交成功", f"你已预约 {listing.title}，等待房东确认。", "appointment")
        log_action("create_appointment", listing.title)
        db.session.commit()
        return redirect(url_for("tenant_dashboard"))

    @app.route("/appointments/<int:appointment_id>/<status>", methods=["POST"])
    @role_required(ROLE_LANDLORD)
    def appointment_update(appointment_id, status):
        appointment = db.session.get(Appointment, appointment_id) or abort(404)
        if appointment.listing.landlord_id != current_user().id:
            abort(403)
        appointment.status = status
        send_user_alert(appointment.tenant, "看房预约状态更新", f"您的预约状态已更新为{status}。")
        add_notification(appointment.tenant_id, "预约状态更新", f"{appointment.listing.title} 的预约状态已更新为{status}。", "appointment")
        log_action("update_appointment", status)
        db.session.commit()
        return redirect(url_for("landlord_dashboard"))

    @app.route("/contracts/new/<int:listing_id>", methods=["POST"])
    @role_required(ROLE_LANDLORD)
    def contract_new(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        tenant = User.query.filter_by(username=request.form["tenant_username"], role=ROLE_TENANT).first()
        if not tenant:
            flash("租客不存在。", "error")
            return redirect(url_for("landlord_dashboard"))
        contract = Contract(
            tenant_id=tenant.id,
            landlord_id=current_user().id,
            listing_id=listing.id,
            start_date=datetime.strptime(request.form["start_date"], "%Y-%m-%d").date(),
            end_date=datetime.strptime(request.form["end_date"], "%Y-%m-%d").date(),
            monthly_rent=int(request.form["monthly_rent"]),
            deposit=int(request.form["deposit"]),
            status="active",
            content=request.form.get("content", "电子租赁合同：双方确认租期、租金、押金、维修责任和违约责任。"),
        )
        listing.status = "rented"
        db.session.add(contract)
        db.session.flush()
        generate_contract_pdf(contract)
        db.session.add(Payment(contract_id=contract.id, tenant_id=tenant.id, landlord_id=current_user().id, amount=contract.monthly_rent, due_date=datetime.utcnow().date() + timedelta(days=30)))
        send_user_alert(tenant, "电子合同已生成", f"房源 {listing.title} 的电子合同已生成，请登录系统查看。")
        add_notification(tenant.id, "电子合同已生成", f"{listing.title} 的电子合同已生成，可在系统中查看。", "contract")
        log_action("create_contract", listing.title)
        db.session.commit()
        return redirect(url_for("landlord_dashboard"))

    @app.route("/contracts/<int:contract_id>/download")
    @login_required
    def contract_download(contract_id):
        contract = db.session.get(Contract, contract_id) or abort(404)
        user = current_user()
        if user.role != ROLE_ADMIN and user.id not in {contract.tenant_id, contract.landlord_id}:
            abort(403)
        if not contract.pdf_path:
            generate_contract_pdf(contract)
            db.session.commit()
        return redirect(contract.pdf_path)

    @app.route("/payments/<int:payment_id>/pay", methods=["POST"])
    @role_required(ROLE_TENANT)
    def payment_pay(payment_id):
        payment = db.session.get(Payment, payment_id) or abort(404)
        if payment.tenant_id != current_user().id:
            abort(403)
        payment.status = "paid"
        payment.paid_at = datetime.utcnow()
        payment.method = request.form.get("method", "card-sandbox")
        send_user_alert(payment.landlord, "租金支付成功", f"{current_user().name} 已支付{payment.amount}元租金。")
        send_user_alert(payment.tenant, "账户动账提醒", f"你已成功支付 {payment.amount} 元租金，账单日期为{payment.due_date}。")
        add_notification(payment.tenant_id, "支付成功", f"{payment.amount} 元租金已支付成功。", "payment")
        add_notification(payment.landlord_id, "收到租金", f"{current_user().name} 已支付{payment.amount}元租金。", "payment")
        log_action("pay_rent", str(payment.amount))
        db.session.commit()
        return redirect(url_for("tenant_dashboard"))

    @app.route("/payments/<int:payment_id>")
    @role_required(ROLE_TENANT)
    def payment_detail(payment_id):
        payment = db.session.get(Payment, payment_id) or abort(404)
        if payment.tenant_id != current_user().id:
            abort(403)
        return render_template("payment_detail.html", payment=payment)

    @app.route("/repairs/new/<int:listing_id>", methods=["POST"])
    @role_required(ROLE_TENANT)
    def repair_new(listing_id):
        repair = Repair(tenant_id=current_user().id, listing_id=listing_id, title=request.form["title"], description=request.form["description"])
        db.session.add(repair)
        listing = db.session.get(Listing, listing_id)
        send_user_alert(listing.landlord, "新的维修申请", f"{current_user().name} 提交了维修申请：{repair.title}")
        add_notification(current_user().id, "维修申请已提交", f"{repair.title} 已提交，等待处理。", "repair")
        log_action("create_repair", repair.title)
        db.session.commit()
        return redirect(url_for("tenant_dashboard"))

    @app.route("/repairs/<int:repair_id>/update", methods=["POST"])
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def repair_update(repair_id):
        repair = db.session.get(Repair, repair_id) or abort(404)
        if current_user().role != ROLE_ADMIN and repair.listing.landlord_id != current_user().id:
            abort(403)
        repair.status = request.form["status"]
        repair.result = request.form.get("result", "")
        send_user_alert(repair.tenant, "维修处理进度更新", f"您的维修申请 {repair.title} 状态为 {repair.status}。")
        add_notification(repair.tenant_id, "维修进度更新", f"{repair.title} 的状态已更新为{repair.status}。", "repair")
        log_action("update_repair", repair.title)
        db.session.commit()
        return redirect(url_for("dashboard"))

    @app.route("/complaints/new/<int:listing_id>", methods=["POST"])
    @role_required(ROLE_TENANT)
    def complaint_new(listing_id):
        complaint = Complaint(tenant_id=current_user().id, listing_id=listing_id, title=request.form["title"], description=request.form["description"])
        db.session.add(complaint)
        admins = User.query.filter_by(role=ROLE_ADMIN).all()
        for admin in admins:
            send_user_alert(admin, "新的投诉待处理", f"{current_user().name} 提交了投诉：{complaint.title}")
        add_notification(current_user().id, "投诉已提交", f"{complaint.title} 已提交，等待管理员处理。", "complaint")
        log_action("create_complaint", complaint.title)
        db.session.commit()
        return redirect(url_for("tenant_dashboard"))

    @app.route("/complaints/<int:complaint_id>/update", methods=["POST"])
    @role_required(ROLE_ADMIN)
    def complaint_update(complaint_id):
        complaint = db.session.get(Complaint, complaint_id) or abort(404)
        complaint.status = request.form["status"]
        complaint.result = request.form.get("result", "")
        send_user_alert(complaint.tenant, "投诉处理结果更新", f"您的投诉 {complaint.title} 已更新为 {complaint.status}。")
        add_notification(complaint.tenant_id, "投诉进度更新", f"{complaint.title} 已更新为 {complaint.status}。", "complaint")
        log_action("update_complaint", complaint.title)
        db.session.commit()
        return redirect(url_for("admin_dashboard"))

    @app.route("/reports")
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def reports():
        region_rows = db.session.query(Listing.region, db.func.count(Listing.id)).group_by(Listing.region).all()
        payment_rows = db.session.query(Payment.status, db.func.coalesce(db.func.sum(Payment.amount), 0)).group_by(Payment.status).all()
        return render_template("reports.html", stats=dashboard_stats(), region_rows=region_rows, payment_rows=payment_rows)

    @app.route("/api/reports")
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def api_reports():
        region_rows = db.session.query(Listing.region, db.func.count(Listing.id)).group_by(Listing.region).all()
        payment_rows = db.session.query(Payment.status, db.func.coalesce(db.func.sum(Payment.amount), 0)).group_by(Payment.status).all()
        return jsonify({"stats": dashboard_stats(), "regions": dict(region_rows), "payments": {status: int(total) for status, total in payment_rows}})

    @app.route("/reports/export.csv")
    @role_required(ROLE_LANDLORD, ROLE_ADMIN)
    def export_reports():
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["指标", "数值"])
        for key, value in dashboard_stats().items():
            writer.writerow([key, value])
        return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=smart_rental_report.csv"})

    @app.route("/admin/logs")
    @role_required(ROLE_ADMIN)
    def logs():
        rows = SystemLog.query.order_by(SystemLog.created_at.desc()).limit(200).all()
        return render_template("logs.html", logs=rows)

    @app.route("/admin/outbox")
    @role_required(ROLE_ADMIN)
    def outbox():
        emails = EmailLog.query.order_by(EmailLog.created_at.desc()).limit(100).all()
        sms = SmsLog.query.order_by(SmsLog.created_at.desc()).limit(100).all()
        return render_template("outbox.html", emails=emails, sms=sms)

    @app.route("/admin/reminders", methods=["POST"])
    @role_required(ROLE_ADMIN)
    def reminders():
        count = send_due_rent_reminders()
        log_action("send_reminders", str(count))
        db.session.commit()
        flash(f"已生成{count}条租金提醒。", "success")
        return redirect(url_for("outbox"))

    @app.route("/admin/generate-bills", methods=["POST"])
    @role_required(ROLE_ADMIN)
    def generate_bills():
        created = generate_monthly_bills()
        log_action("generate_bills", str(created))
        db.session.commit()
        flash(f"已生成{created}条自动账单。", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/listings/<int:listing_id>/<status>", methods=["POST"])
    @role_required(ROLE_ADMIN)
    def listing_approval(listing_id, status):
        listing = db.session.get(Listing, listing_id) or abort(404)
        if status not in {"approved", "rejected", "pending"}:
            abort(400)
        listing.approval_status = status
        add_notification(listing.landlord_id, "房源审核状态更新", f"{listing.title} 已更新为 {status}。", "listing")
        log_action("listing_approval", f"{listing.id}:{status}")
        db.session.commit()
        return redirect(url_for("admin_dashboard"))

    @app.route("/favorites/<int:listing_id>", methods=["POST"])
    @role_required(ROLE_TENANT)
    def favorite_toggle(listing_id):
        favorite = Favorite.query.filter_by(user_id=current_user().id, listing_id=listing_id).first()
        if favorite:
            db.session.delete(favorite)
            log_action("unfavorite_listing", str(listing_id))
        else:
            db.session.add(Favorite(user_id=current_user().id, listing_id=listing_id))
            log_action("favorite_listing", str(listing_id))
        db.session.commit()
        return redirect(url_for("listing_detail", listing_id=listing_id))

    @app.route("/reviews/new/<int:listing_id>", methods=["POST"])
    @role_required(ROLE_TENANT)
    def review_new(listing_id):
        listing = db.session.get(Listing, listing_id) or abort(404)
        review = Review(
            user_id=current_user().id,
            listing_id=listing.id,
            rating=int(request.form["rating"]),
            service_rating=int(request.form.get("service_rating", 5)),
            comment=request.form.get("comment", "").strip(),
        )
        db.session.add(review)
        add_notification(listing.landlord_id, "鏀跺埌鏂拌瘎浠?", f"{current_user().name} 瀵?{listing.title} 鎻愪氦浜嗘柊璇勪环銆?", "review")
        log_action("create_review", str(listing_id))
        db.session.commit()
        return redirect(url_for("listing_detail", listing_id=listing.id))

    @app.route("/notifications")
    @login_required
    def notifications():
        rows = Notification.query.filter_by(user_id=current_user().id).order_by(Notification.created_at.desc()).all()
        return render_template("notifications.html", notifications=rows)

    @app.route("/notifications/<int:notification_id>/read", methods=["POST"])
    @login_required
    def notification_read(notification_id):
        row = db.session.get(Notification, notification_id) or abort(404)
        if row.user_id != current_user().id:
            abort(403)
        row.is_read = True
        db.session.commit()
        return redirect(url_for("notifications"))

    @app.route("/admin/operations")
    @role_required(ROLE_ADMIN)
    def operations():
        overview = admin_overview_stats()
        payment_rows = db.session.query(Payment.status, db.func.count(Payment.id)).group_by(Payment.status).all()
        region_rows = db.session.query(Listing.region, db.func.count(Listing.id)).group_by(Listing.region).all()
        return render_template("operations.html", overview=overview, payment_rows=payment_rows, region_rows=region_rows)

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        user = current_user()
        if request.method == "POST":
            user.name = request.form["name"]
            user.email = request.form.get("email", "")
            user.phone = request.form.get("phone", "")
            user.profile_text = request.form.get("profile", "")
            log_action("update_profile", user.username)
            db.session.commit()
            return redirect(url_for("profile"))
        favorites = Favorite.query.filter_by(user_id=user.id).order_by(Favorite.created_at.desc()).limit(6).all()
        history = ViewingHistory.query.filter_by(user_id=user.id).order_by(ViewingHistory.viewed_at.desc()).limit(8).all()
        return render_template("profile.html", user=user, favorites=favorites, history=history)

    # ---- AI 鍔╂墜鎺ュ彛 ----
    @app.route("/api/ai/chat", methods=["POST"])
    def ai_chat():
        data = request.get_json(silent=True) or {}
        message = (data.get("message") or "").strip()
        session_id = (data.get("session_id") or "").strip()
        if not message:
            return jsonify({"reply": "请输入您的问题，我来帮您解答。", "intent": "general", "listings": [], "session_id": session_id})
        user = current_user()
        base_url = request.host_url.rstrip("/")
        result = handle_ai_chat(message, user=user, base_url=base_url, session_id=session_id)
        return jsonify(result)

    @app.route("/api/ai/clear", methods=["POST"])
    def ai_clear():
        """清除指定会话的对话历史，开始新对话"""
        data = request.get_json(silent=True) or {}
        session_id = (data.get("session_id") or "").strip()
        if session_id and session_id in CONVERSATIONS:
            del CONVERSATIONS[session_id]
        return jsonify({"ok": True, "session_id": session_id})


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)

