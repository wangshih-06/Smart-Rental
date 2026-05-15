import sys, traceback
sys.path.insert(0, 'e:/智能房屋租赁系统')
from app import create_app, db, Listing, User, Review
from flask import render_template, url_for

app = create_app()
with app.test_request_context('/listings/1'):
    try:
        listing = db.session.get(Listing, 1)
        print('Listing:', listing.title)
        from app import listing_map_payload, is_favorited, invite_code_for_user, ROLE_TENANT, ROLE_ADMIN, ROLE_LANDLORD, current_user
        
        user = current_user()
        print('User:', user)
        
        result = render_template(
            "listing_detail.html",
            listing=listing,
            recommendations=[],
            reviews=[],
            average_rating=0,
            favorited=False,
            map_listing=listing_map_payload(listing),
            share_url="http://localhost/listings/1",
            poster_url="http://localhost/listings/1/poster.svg",
            invite_code="GUEST",
            og_title=listing.title,
            og_description="test",
            og_image=listing.cover_photo,
            og_url="http://localhost/listings/1",
        )
        print('RENDER OK, length:', len(result))
    except Exception:
        traceback.print_exc()
