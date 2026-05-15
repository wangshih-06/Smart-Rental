import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import Appointment, Complaint, Contract, Listing, Payment, Repair, User, app, db


def ensure_workspace_for(username: str):
    user = User.query.filter_by(username=username).first()
    if not user:
        print(f"user_not_found={username}")
        return

    listings = Listing.query.order_by(Listing.id).all()
    if len(listings) < 4:
        print("not_enough_listings")
        return

    landlord_ids = {listing.landlord_id for listing in listings[:4]}
    primary_landlord_id = listings[0].landlord_id

    if Appointment.query.filter_by(tenant_id=user.id).count() < 4:
        Appointment.query.filter_by(tenant_id=user.id).delete()
        appointment_specs = [
            (listings[0].id, datetime.utcnow() + timedelta(days=1), "confirmed", "已和房东确认，准备周末实地看房。"),
            (listings[1].id, datetime.utcnow() + timedelta(days=2), "pending", "想重点看看采光和厨房。"),
            (listings[2].id, datetime.utcnow() + timedelta(days=4), "rejected", "房东表示当前时间段已排满。"),
            (listings[3].id, datetime.utcnow() + timedelta(days=5), "pending", "想带家人一起看房。"),
        ]
        for listing_id, visit_time, status, note in appointment_specs:
            db.session.add(
                Appointment(
                    tenant_id=user.id,
                    listing_id=listing_id,
                    visit_time=visit_time,
                    status=status,
                    note=note,
                )
            )

    contract = Contract.query.filter_by(tenant_id=user.id).order_by(Contract.id.desc()).first()
    if not contract:
        listing = listings[4]
        contract = Contract(
            tenant_id=user.id,
            landlord_id=listing.landlord_id,
            listing_id=listing.id,
            start_date=datetime.utcnow().date() - timedelta(days=20),
            end_date=datetime.utcnow().date() + timedelta(days=345),
            monthly_rent=listing.rent,
            deposit=listing.deposit,
            status="active",
            content="演示合同：租期一年，按月支付，支持线上账单提醒和维修流程追踪。",
        )
        db.session.add(contract)
        db.session.flush()

    if Payment.query.filter_by(tenant_id=user.id).count() < 4:
        Payment.query.filter_by(tenant_id=user.id).delete()
        payment_specs = [
            (contract.monthly_rent, datetime.utcnow().date() - timedelta(days=5), datetime.utcnow() - timedelta(days=4), "paid"),
            (contract.monthly_rent, datetime.utcnow().date() + timedelta(days=7), None, "unpaid"),
            (contract.monthly_rent, datetime.utcnow().date() + timedelta(days=37), None, "unpaid"),
            (contract.monthly_rent, datetime.utcnow().date() - timedelta(days=35), datetime.utcnow() - timedelta(days=34), "paid"),
        ]
        for amount, due_date, paid_at, status in payment_specs:
            db.session.add(
                Payment(
                    contract_id=contract.id,
                    tenant_id=user.id,
                    landlord_id=contract.landlord_id,
                    amount=amount,
                    due_date=due_date,
                    paid_at=paid_at,
                    status=status,
                    method="sandbox" if status == "paid" else "bank_transfer",
                )
            )

    if Repair.query.filter_by(tenant_id=user.id).count() < 3:
        Repair.query.filter_by(tenant_id=user.id).delete()
        repair_specs = [
            (listings[4].id, "卧室空调制冷一般", "晚上开空调后温度下降较慢，希望安排检查。", "processing", "已联系维修师傅，预计今晚 7 点上门。"),
            (listings[4].id, "厨房插座松动", "靠近微波炉位置的插座接触不稳定。", "submitted", ""),
            (listings[5].id, "卫生间门锁卡顿", "门锁有时无法顺利回弹。", "done", "门锁弹簧已更换，问题已处理。"),
        ]
        for listing_id, title, description, status, result in repair_specs:
            db.session.add(
                Repair(
                    tenant_id=user.id,
                    listing_id=listing_id,
                    title=title,
                    description=description,
                    status=status,
                    result=result,
                )
            )

    if Complaint.query.filter_by(tenant_id=user.id).count() < 3:
        Complaint.query.filter_by(tenant_id=user.id).delete()
        complaint_specs = [
            (listings[4].id, "楼道夜间噪音较大", "周五晚上楼道聊天声音持续较久，希望物业协调。", "processing", "管理员已通知物业与楼层住户沟通。"),
            (listings[5].id, "公共区域保洁频率偏低", "电梯口地面连续两天没有清扫。", "submitted", ""),
            (listings[4].id, "停车位指引不清晰", "访客停车区和月租车位标识不够醒目。", "done", "物业已补充临时标识并计划下周完善导视。"),
        ]
        for listing_id, title, description, status, result in complaint_specs:
            db.session.add(
                Complaint(
                    tenant_id=user.id,
                    listing_id=listing_id,
                    title=title,
                    description=description,
                    status=status,
                    result=result,
                )
            )

    db.session.commit()
    print(f"user={username}")
    print(f"appointments={Appointment.query.filter_by(tenant_id=user.id).count()}")
    print(f"payments={Payment.query.filter_by(tenant_id=user.id).count()}")
    print(f"repairs={Repair.query.filter_by(tenant_id=user.id).count()}")
    print(f"complaints={Complaint.query.filter_by(tenant_id=user.id).count()}")


with app.app_context():
    ensure_workspace_for("tenant")
    ensure_workspace_for("tenant2")
    ensure_workspace_for("wyj")
