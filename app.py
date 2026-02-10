import os
from datetime import datetime
from flask import Flask, render_template, redirect, url_for, request, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_socketio import SocketIO, emit, join_room

# -------------------- App Configuration --------------------
app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.jinja_env.cache = {}
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = os.environ.get('SECRET_KEY', 'supersecretkey')

db = SQLAlchemy(app)
socketio = SocketIO(app)

# -------------------- Database Models --------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(120))
    last_name = db.Column(db.String(120))
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class LostItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(255))
    description = db.Column(db.Text, nullable=False)
    date_lost = db.Column(db.String(50))
    time_lost = db.Column(db.String(50))
    location = db.Column(db.String(200), nullable=False)
    circumstances = db.Column(db.Text)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(50))
    reward_amount = db.Column(db.Float)
    currency = db.Column(db.String(10))
    priority = db.Column(db.String(20))
    additional_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class FoundItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    condition = db.Column(db.String, nullable=False)
    date_found = db.Column(db.String(50))
    time_found = db.Column(db.String(50))
    location = db.Column(db.String(200), nullable=False)
    locationDetails = db.Column(db.String(200), nullable=False)
    currentLocation = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(50))
    contactMethod = db.Column(db.String(50))
    availability = db.Column(db.Text)
    additional_notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class MatchedItems(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    lost_item_id = db.Column(db.Integer, db.ForeignKey('lost_item.id'), nullable=False)
    found_item_id = db.Column(db.Integer, db.ForeignKey('found_item.id'), nullable=False)
    match_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default="pending")  # pending, approved, completed

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(db.Integer, nullable=False)
    sender_id = db.Column(db.Integer, nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)   # 👈 IMPORTANT
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    rating = db.Column(db.Integer)  # 1 to 5 stars
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# -------------------- Create Tables --------------------
with app.app_context():
    db.create_all()

# -------------------- Routes --------------------
@app.route('/')
def homepage():
    user_name = session.get('user_name')
    user_id = session.get('user_id')
    user_initial = user_name[0].upper() if user_name else None

    active_users = User.query.count()
    total_reports = LostItem.query.count() + FoundItem.query.count()
    successful_matches = MatchedItems.query.filter_by(status="completed").count()

    # REMOVED .limit(6) so "Show More" button works
    feedbacks = db.session.query(
        Feedback, User
    ).join(User, Feedback.user_id == User.id)\
     .order_by(Feedback.created_at.desc())\
     .all() 

    return render_template(
        'homepage.html',
        user_name=user_name,
        user_id=user_id,
        user_initial=user_initial,
        active_users=active_users,
        total_reports=total_reports,
        successful_matches=successful_matches,
        feedbacks=feedbacks
    )



@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').strip().lower()
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['user_name'] = f"{user.first_name} {user.last_name}"
            return redirect(url_for('homepage'))
        else:
            return render_template('login.html', login_error="Invalid Email or Password")

    return render_template('login.html')
@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    rating = request.form.get('rating')
    comment = request.form.get('comment')

    new_feedback = Feedback(
        user_id=session['user_id'],
        rating=int(rating),
        comment=comment
    )
    db.session.add(new_feedback)
    db.session.commit()

    return redirect(url_for('homepage'))


@app.route('/signup', methods=['POST'])
def signup():
    first = request.form.get('firstName').strip()
    last = request.form.get('lastName').strip()
    email = request.form.get('email').strip().lower()
    password = request.form.get('password')
    confirm = request.form.get('confirmPassword')

    if password != confirm:
        return render_template('login.html', signup_error="Passwords do not match")

    if User.query.filter_by(email=email).first():
        return render_template('login.html', signup_error="Email already registered")

    hashed_pw = generate_password_hash(password)
    new_user = User(first_name=first, last_name=last, email=email, password_hash=hashed_pw)
    db.session.add(new_user)
    db.session.commit()

    return render_template('login.html', signup_success="Account created successfully! Please login.")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('homepage'))

@app.route('/check_email_exists', methods=['POST'])
def check_email_exists():
    data = request.get_json()
    email = data.get('email')
    
    # Database mein user check karein
    user = User.query.filter_by(email=email).first()
    
    if user:
        return jsonify({'exists': True})
    else:
        return jsonify({'exists': False})

@app.route('/lost-item')
def lost_item_form():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_name = session.get('user_name')
    user_id = session.get('user_id')
    user_initial = user_name[0].upper() if user_name else None
    return render_template('lost_item_form2.html', user_name=user_name, user_id=user_id, user_initial=user_initial)

@app.route('/found-item')
def found_item_form():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_name = session.get('user_name')
    user_id = session.get('user_id')
    user_initial = user_name[0].upper() if user_name else None
    return render_template('found_item_form.html', user_name=user_name, user_id=user_id, user_initial=user_initial)

# -------------------- Submit Lost Item --------------------
@app.route('/submit_lost_item', methods=['POST'])
def submit_lost_item():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # --- (all existing lost item logic) ---
    item_name = request.form.get('itemName')
    description = request.form.get('description')
    date_lost = request.form.get('dateLost')
    time_lost = request.form.get('timeLost')
    location = request.form.get('location')
    circumstances = request.form.get('circumstances')
    email = request.form.get('email')
    phone = request.form.get('phone')
    reward_amount = request.form.get('rewardAmount')
    currency = request.form.get('currency')
    priority = request.form.get('priority')
    additional_notes = request.form.get('additionalNotes')
    selected_category_slug = request.form.get('category')

    doc_type = ""
    document_secret = ""
    final_category = "Uncategorized Item"

    if selected_category_slug and selected_category_slug not in ['documents', 'id', 'passport', 'certificate', 'license', 'other']:
        sub_item_key = selected_category_slug + '-item'
        sub_item_val = request.form.get(sub_item_key)
        other_text_field_name = selected_category_slug + '-other'
        other_text_value = request.form.get(other_text_field_name)

        if sub_item_val == "other" and other_text_value and other_text_value.strip() != "":
            final_category = other_text_value.strip()
        elif sub_item_val and sub_item_val != "other":
            final_category = sub_item_val.strip()
        elif selected_category_slug == 'other' and other_text_value and other_text_value.strip() != "":
            final_category = other_text_value.strip()
        else:
            final_category = selected_category_slug
    elif selected_category_slug in ['documents', 'id', 'passport', 'certificate', 'license', 'other']:
        doc_type = request.form.get('documents-item', '').strip()
        document_secret = request.form.get('documents-secret', '').strip()
        if doc_type != "":
            if document_secret != "":
                final_category = f"{doc_type}({document_secret})"
            else:
                final_category = doc_type
        else:
            final_category = "document"

    try:
        reward_amount = reward_amount.strip() if reward_amount else ''
        reward_amount = float(reward_amount) if reward_amount != '' else None
    except ValueError:
        reward_amount = None

    lost_item = LostItem(
        item_name=item_name or "Lost Item",
        category=final_category,
        description=description,
        date_lost=date_lost,
        time_lost=time_lost,
        location=location,
        circumstances=circumstances,
        email=email,
        phone=phone,
        reward_amount=reward_amount,
        currency=currency,
        priority=priority,
        additional_notes=additional_notes
    )

    db.session.add(lost_item)
    db.session.commit()

    # -------------------- Real-Time Notification for Lost Item --------------------
    # Check if any found items match this lost item
    from sqlalchemy import and_
    matching_found_items = FoundItem.query.filter(
        FoundItem.email != lost_item.email, # Khud ka item match na ho
        FoundItem.item_name.ilike(f"%{lost_item.item_name}%"),
        FoundItem.location.ilike(f"%{lost_item.location}%"),
        FoundItem.category == lost_item.category
    ).all()

    for found_item in matching_found_items:
        # Check karo ke ye found_item pehle se kisi ke saath 'completed' to nahi hai
        already_completed = MatchedItems.query.filter_by(
            found_item_id=found_item.id, 
            status="completed"
        ).first()

        if not already_completed:
            existing_match = MatchedItems.query.filter_by(
                lost_item_id=lost_item.id, 
                found_item_id=found_item.id
            ).first()
            
            if not existing_match:
                new_match = MatchedItems(
                    lost_item_id=lost_item.id,
                    found_item_id=found_item.id,
                    status="pending"
                )
                db.session.add(new_match)
            found_user = User.query.filter_by(email=found_item.email).first()
            if found_user:
                socketio.emit(
                    'notification',
                    {'message': f"Found item '{found_item.item_name}' may match your lost item '{lost_item.item_name}'."},
                    room=f"user_{found_user.id}"
                )
    db.session.commit()

    return render_template('lost_item_form2.html', success_message="✅ Your lost item report has been submitted successfully!")

# -------------------- Submit Found Item --------------------
@app.route('/submit_found_item', methods=['POST'])
def submit_found_item():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # --- (all existing found item logic) ---
    item_name = request.form.get('itemName')
    description = request.form.get('description')
    condition = request.form.get('condition')
    date_found = request.form.get('dateFound')
    time_found = request.form.get('timeFound')
    location = request.form.get('location')
    locationDetails = request.form.get('locationDetails')
    currentLocation = request.form.get('currentLocation')
    email = request.form.get('email')
    phone = request.form.get('phone')
    contactMethod = request.form.get('contactMethod')
    availability = request.form.get('availability')
    additional_notes = request.form.get('additionalNotes')
    selected_category_slug = request.form.get('category')

    doc_type = ""
    document_secret = ""
    final_category = "Uncategorized Item"

    if selected_category_slug and selected_category_slug not in ['documents', 'id', 'passport', 'certificate', 'license', 'other']:
        sub_item_key = selected_category_slug + '-item'
        sub_item_val = request.form.get(sub_item_key)
        other_text_field_name = selected_category_slug + '-other'
        other_text_value = request.form.get(other_text_field_name)

        if sub_item_val == "other" and other_text_value and other_text_value.strip() != "":
            final_category = other_text_value.strip()
        elif sub_item_val and sub_item_val != "other":
            final_category = sub_item_val.strip()
        elif selected_category_slug == 'other' and other_text_value and other_text_value.strip() != "":
            final_category = other_text_value.strip()
        else:
            final_category = selected_category_slug
    elif selected_category_slug in ['documents', 'id', 'passport', 'certificate', 'license', 'other']:
        doc_type = request.form.get('documents-item', '').strip()
        document_secret = request.form.get('documents-secret', '').strip()
        if doc_type != "":
            if document_secret != "":
                final_category = f"{doc_type}({document_secret})"
            else:
                final_category = doc_type
        else:
            final_category = "document"

    found_item = FoundItem(
        item_name=item_name or "Found Item",
        category=final_category,
        description=description,
        condition=condition or "Unknown",
        date_found=date_found,
        time_found=time_found,
        location=location,
        locationDetails=locationDetails,
        currentLocation=currentLocation,
        email=email,
        phone=phone,
        contactMethod=contactMethod,
        availability=availability,
        additional_notes=additional_notes
    )

    db.session.add(found_item)
    db.session.commit()

    # -------------------- Matching Logic + Notifications --------------------
    # def find_possible_matches(found_item):
    #     possible_matches = LostItem.query.filter(
    #         LostItem.item_name.ilike(f"%{found_item.item_name}%"),
    #         LostItem.location.ilike(f"%{found_item.location}%"),
    #         LostItem.category == found_item.category
    #     ).all()
    #     matches = []
    #     for lost in possible_matches:
    #         description_match = lost.description.lower() in found_item.description.lower() or found_item.description.lower() in lost.description.lower()
    #         date_match = lost.date_lost == found_item.date_found
    #         try:
    #             lost_time = datetime.strptime(lost.time_lost, "%H:%M")
    #             found_time = datetime.strptime(found_item.time_found, "%H:%M")
    #             time_match = abs((found_time - lost_time).total_seconds()) <= 2*3600
    #         except:
    #             time_match = True
    #         if description_match and date_match and time_match:
    #             matches.append(lost)
    #     return matches
    
    def find_possible_matches(found_item):
        # 1. Filter out items submitted by the SAME user
        # 2. Join with MatchedItems to exclude already 'completed' lost items
        possible_matches = LostItem.query.filter(
            LostItem.email != found_item.email, # Self-match prevention
            LostItem.item_name.ilike(f"%{found_item.item_name}%"),
            LostItem.location.ilike(f"%{found_item.location}%"),
            LostItem.category == found_item.category
        ).all()

        matches = []
        for lost in possible_matches:
            # Check if this lost item is already part of a completed match
            is_finished = MatchedItems.query.filter_by(
                lost_item_id=lost.id, 
                status="completed"
            ).first()

            if is_finished:
                continue # Skip completed items

            # --- Baaki ka scoring logic jo pehle tha ---
            score = 0
            if lost.description and found_item.description:
                common_words = set(lost.description.lower().split()) & set(found_item.description.lower().split())
                if len(common_words) >= 1: score += 1
            
            if lost.date_lost == found_item.date_found: score += 1

            if score >= 1:
                matches.append(lost)

        return matches


    matches = find_possible_matches(found_item)
    for lost_item in matches:
        existing = MatchedItems.query.filter_by(lost_item_id=lost_item.id, found_item_id=found_item.id).first()
        if not existing:
            new_match = MatchedItems(
                lost_item_id=lost_item.id,
                found_item_id=found_item.id,
                status="pending"
            )
            db.session.add(new_match)
            lost_user = User.query.filter_by(email=lost_item.email).first()
            if lost_user:
                socketio.emit(
                    'notification',
                    {'message': f"Your lost item '{lost_item.item_name}' may match with found item '{found_item.item_name}'."},
                    room=f"user_{lost_user.id}"
                )
    db.session.commit()

    return render_template('found_item_form.html', success_message="✅ Your found item report has been submitted successfully!")

# -------------------- SECURE CHAT ROUTES --------------------
@app.route('/chat/<int:match_id>')
def chat(match_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    # unread messages read mark
    Message.query.filter_by(
        match_id=match_id,
        is_read=False
    ).filter(
        Message.sender_id != session['user_id']
    ).update({"is_read": True})

    db.session.commit()

    match = MatchedItems.query.get_or_404(match_id)
    messages = Message.query.filter_by(match_id=match_id).order_by(Message.created_at.asc()).all()

    # 🔴 SAMNE WALE USER KA NAME FIND KARNA
    lost_item = LostItem.query.get(match.lost_item_id)
    found_item = FoundItem.query.get(match.found_item_id)

    other_user = None

    if lost_item and lost_item.email:
        if lost_item.email.lower() != User.query.get(session['user_id']).email.lower():
            other_user = User.query.filter_by(email=lost_item.email).first()

    if not other_user and found_item and found_item.email:
        other_user = User.query.filter_by(email=found_item.email).first()

    other_user_name = "User"
    if other_user:
        other_user_name = f"{other_user.first_name} {other_user.last_name}"
        
    other_user_initial = other_user_name[0].upper() if other_user_name else ""

    return render_template(
        'chat.html',
        messages=messages,
        match=match,
        other_user_name=other_user_name,
        other_user_initial=other_user_initial
    )


@app.route('/send_message/<int:match_id>', methods=['POST'])
def send_message(match_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    text = request.form.get('message')
    if text and text.strip() != "":
        new_message = Message(
            match_id=match_id,
            sender_id=session['user_id'],
            message=text.strip(),
            is_read=False)
        db.session.add(new_message)
        db.session.commit()

    return redirect(url_for('chat', match_id=match_id))

@app.route('/get_message_counts')
def get_message_counts():
    if 'user_id' not in session:
        return jsonify([])

    user_id = session['user_id']

    # har match ke unread messages count
    results = db.session.query(
        Message.match_id,
        db.func.count(Message.id)
    ).filter(
        Message.is_read == False,
        Message.sender_id != user_id
    ).group_by(Message.match_id).all()

    return jsonify([
        {
            "match_id": match_id,
            "count": count
        } for match_id, count in results
    ])

from flask import jsonify

@app.route('/get_notifications')
def get_notifications():
    if 'user_id' not in session:
        return jsonify([])

    user = User.query.get(session['user_id'])
    if not user:
        return jsonify([])

    user_email = user.email
    notifications = []

    # Fetch all pending matches
    matches = MatchedItems.query.filter_by(status="pending").all()

    for match in matches:
        lost = LostItem.query.get(match.lost_item_id)
        found = FoundItem.query.get(match.found_item_id)

        if not lost or not found:
            continue

        # Check if logged-in user owns the lost item
        if lost.email.lower() == user_email.lower():  # case-insensitive match
            notifications.append({
                "message": f"✅ Your lost item '{lost.item_name}' may have been found by '{found.email}'",
                "match_id": match.id,
                "status": match.status
            })
        # Check if logged-in user owns the found item
        elif found.email.lower() == user_email.lower():  # case-insensitive match
            notifications.append({
                "message": f"✅ Your found item '{found.item_name}' may match with lost item '{lost.email}'",
                "match_id": match.id,
                "status": match.status
            })

    return jsonify(notifications)

@app.route('/update_match_status', methods=['POST'])
def update_match_status():
    if 'user_id' not in session:
        return jsonify({"success": False}), 401

    data = request.get_json()
    match_id = data.get('match_id')
    new_status = data.get('status')

    if new_status not in ['completed', 'rejected']:
        return jsonify({"success": False}), 400

    match = MatchedItems.query.get(match_id)
    if not match:
        return jsonify({"success": False}), 404

    match.status = new_status
    db.session.commit()

    return jsonify({"success": True})


# -------------------- SocketIO Events --------------------
@socketio.on('join_room')
def handle_join(data):
    room = data.get('room')
    if room:
        join_room(room)
        emit('joined', {'room': room})
        # ===== REAL-TIME CHAT SOCKET EVENTS =====

@socketio.on('join_chat')
def join_chat(data):
    match_id = data.get('match_id')
    if match_id:
        join_room(f"match_{match_id}")


@socketio.on('send_message')
def handle_send_message(data):
    match_id = data.get('match_id')
    sender_id = data.get('sender_id')
    message_text = data.get('message')

    if not message_text:
        return

    # Message DB mein save
    msg = Message(
        match_id=match_id,
        sender_id=sender_id,
        message=message_text
    )
    db.session.add(msg)
    db.session.commit()

    # Dono users ko real-time message bhejo
    socketio.emit(
        'receive_message',
        {
            'sender_id': sender_id,
            'message': message_text,
            'timestamp': msg.created_at.strftime('%H:%M')
        },
        room=f"match_{match_id}"
    )


# -------------------- Run App --------------------
if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
