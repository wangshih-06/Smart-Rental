import sys, traceback
sys.path.insert(0, 'e:/智能房屋租赁系统')
from app import create_app, db, Listing, Review, ViewingHistory, User
from app import current_user, log_action, recommendation_score, listing_map_payload
from app import is_favorited, invite_code_for_user, ROLE_TENANT

app = create_app()
with app.app_context():
    listing = db.session.get(Listing, 1)
    print("1. Got listing:", listing.title if listing else "NOT FOUND")
    
    print("2. views before:", listing.views)
    listing.views += 1
    print("2. views after:", listing.views)
    
    user = current_user()
    print("3. current_user:", user)
    
    if user:
        print("4. Adding viewing history...")
        db.session.add(ViewingHistory(user_id=user.id, listing_id=listing.id))
    
    print("5. log_action...")
    log_action("view_listing", listing.title)
    
    print("6. commit...")
    db.session.commit()
    print("6. done")
    
    print("7. recommendations...")
    recommendations = [
        item for item in Listing.query.filter(Listing.id != listing.id, Listing.approval_status == "approved").all()
    ]
    print("7. rec count:", len(recommendations))
    
    print("8. reviews...")
    reviews = Review.query.filter_by(listing_id=listing.id).order_by(Review.created_at.desc()).all()
    print("8. review count:", len(reviews))
    
    print("9. og_image...")
    cover_photo = listing.cover_photo
    print("9. cover_photo:", repr(cover_photo))
    if cover_photo:
        print("9. startswith check:", cover_photo.startswith(("http://", "https://")))
    
    print("ALL OK!")
