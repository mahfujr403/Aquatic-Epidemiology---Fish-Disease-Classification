from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user

from aquadiag.model_loader import get_model
from . import db
from . import models
from .demo_admin import is_demo_admin, is_shared_account, own_predictions, remember_photo
import os
import uuid
import math
from sqlalchemy import func

import numpy as np
from io import BytesIO
from PIL import Image
try:
    import cloudinary
    import cloudinary.uploader
except ImportError:
    cloudinary = None

pred_bp = Blueprint('pred', __name__)

HEALTHY = 'Healthy Fish'


def _feedback_redirect_target():
    """Return a safe local redirect target for feedback flow."""
    next_url = (request.form.get('next') or '').strip()
    if next_url.startswith('/') and not next_url.startswith('//'):
        return next_url

    ref = request.referrer or ''
    if '/history' in ref:
        return url_for('pred.history')
    return url_for('pred.predict_get')


def _refuse_photo(message, status):
    return render_template('prediction.html', error=message,
                           class_names=current_app.config.get('CLASS_NAMES', [])), status


def result_kind(predicted_class):
    """Return 'healthy', 'disease', or 'unknown' if the model was not sure enough."""
    if predicted_class == HEALTHY:
        return 'healthy'
    return 'disease' if predicted_class in current_app.config['CLASS_NAMES'] else 'unknown'


def _open_photo(file_bytes):
    """Return the photo, or None if it has too many pixels. The pixels are not read yet."""
    try:
        photo = Image.open(BytesIO(file_bytes))
    except Image.DecompressionBombError:
        return None
    limit = current_app.config['MAX_PHOTO_MEGAPIXELS'] * 1_000_000
    return photo if photo.width * photo.height <= limit else None


@pred_bp.route('/predict', methods=['GET'])
@login_required
def predict_get():
    class_names = current_app.config.get('CLASS_NAMES', [])
    return render_template('prediction.html', class_names=class_names)


@pred_bp.route('/predict', methods=['POST'])
@login_required
def predict_disease():
    try:
        image = request.files.get('image')
        if not image or image.filename == '':
            flash('Please upload an image.', 'error')
            return redirect(url_for('pred.predict_get'))

        allowed = current_app.config.get('ALLOWED_EXTENSIONS', set())
        filename = (image.filename or '').strip()
        if not filename or '.' not in filename or filename.rsplit('.', 1)[1].lower() not in allowed:
            flash('Invalid file type. Please upload PNG, JPG, JPEG, WEBP or GIF.', 'error')
            return redirect(url_for('pred.predict_get'))

        # read file bytes once and reuse for prediction + upload
        file_bytes = image.read()

        # prepare image array for model prediction (in-memory)
        try:
            pil_img = _open_photo(file_bytes)
            if pil_img is None:
                return _refuse_photo(
                    f"This photo has more than {current_app.config['MAX_PHOTO_MEGAPIXELS']} megapixels. "
                    "Please choose a smaller one.", 413)
            pil_img = pil_img.convert('RGB')
            pil_img = pil_img.resize((224, 224))
        except Exception:  # Pillow has many kinds of errors for a broken file.
            current_app.logger.warning('A photo could not be read', exc_info=True)
            return _refuse_photo('This file could not be read as a photo. Please choose another one.', 400)
        img_array = np.array(pil_img, dtype=np.float32)
        img_array = np.expand_dims(img_array, axis=0)

        model = current_app.config.get("MODEL")

        if model is None:
            model = get_model()
            current_app.config["MODEL"] = model

        prediction = model.predict(img_array)[0]
        class_names = current_app.config.get('CLASS_NAMES', [])

        top_idx = int(np.argmax(prediction))
        top_class = class_names[top_idx]
        top_confidence = float(prediction[top_idx])

        # If confidence below threshold, show unknown label instead
        threshold = current_app.config.get('CONFIDENCE_THRESHOLD', 0.75)
        unknown_label = current_app.config.get('UNKNOWN_LABEL', 'Unknown')
        if top_confidence < float(threshold):
            display_class = unknown_label
        else:
            display_class = top_class

        # Build sorted all-predictions list for breakdown display
        all_predictions = sorted(
            [(class_names[i], float(prediction[i]) * 100) for i in range(len(class_names))],
            key=lambda x: x[1],
            reverse=True,
        )

        # attempt to upload original file bytes to Cloudinary; fall back to saving locally
        image_url = None
        try:
            # configure cloudinary from app config if provided and module is available
            cloudinary_cloud = current_app.config.get('CLOUDINARY_CLOUD_NAME')
            cloudinary_key = current_app.config.get('CLOUDINARY_API_KEY')
            cloudinary_secret = current_app.config.get('CLOUDINARY_API_SECRET')
            if cloudinary and cloudinary_cloud and cloudinary_key and cloudinary_secret:
                try:
                    # ensure cloud name is a string
                    cloudinary.config(cloud_name=str(cloudinary_cloud), api_key=str(cloudinary_key), api_secret=str(cloudinary_secret), secure=True)
                    current_app.logger.info('Attempting Cloudinary upload')
                    # upload bytes
                    res = cloudinary.uploader.upload(BytesIO(file_bytes), folder=current_app.config.get('CLOUDINARY_FOLDER', 'aquadiag/uploads'), use_filename=True, unique_filename=True)
                    image_url = res.get('secure_url')
                    current_app.logger.info(f'Cloudinary upload succeeded: {image_url}')
                except Exception as exc:
                    current_app.logger.exception('Cloudinary upload failed')
                    image_url = None
        except Exception:
            image_url = None

        if not image_url:
            # fallback: write locally (like before)
            ext = filename.rsplit('.', 1)[1].lower()
            unique_name = f"{uuid.uuid4()}.{ext}"
            upload_dir = current_app.config.get('UPLOAD_DIR', os.path.join('static', 'uploads'))
            os.makedirs(upload_dir, exist_ok=True)
            local_path = os.path.join(upload_dir, unique_name)
            with open(local_path, 'wb') as f:
                f.write(file_bytes)
            # store path relative to server root for templates that expect '/path'
            image_url = local_path.replace('\\', '/')

        # Link prediction to a model registry entry (create if missing)
        model_filename = os.path.basename(current_app.config.get('MODEL_PATH', '') or '')
        model_entry = None
        if model_filename:
            model_entry = models.ModelRegistry.query.filter_by(filename=model_filename).first()
            if model_entry is None:
                # create a minimal registry record
                model_entry = models.ModelRegistry(
                    name=model_filename,
                    metrics=None,
                    version='',
                    filename=model_filename,
                )
                db.session.add(model_entry)
                db.session.flush()  # ensure id is available

        pred_row = models.Prediction(
            predicted_class=display_class,
            confidence=top_confidence,
            model_used=model_filename or os.path.basename(current_app.config.get('MODEL_PATH', '')),
            model_id=(model_entry.id if model_entry is not None else None),
            image_path=image_url,
            user_id=current_user.id,
        )

        # persist prediction and per-class scores (normalized in separate table)
        db.session.add(pred_row)
        db.session.flush()  # assign pred_row.id

        # ensure class label rows exist and insert prediction_scores
        class_map = {c.name: c.id for c in models.ClassLabel.query.all()}
        score_rows = []
        for i, cname in enumerate(class_names):
            cid = class_map.get(cname)
            if cid is None:
                cl = models.ClassLabel(name=cname)
                db.session.add(cl)
                db.session.flush()
                cid = cl.id
                class_map[cname] = cid

            score = float(prediction[i])
            score_rows.append(models.PredictionScore(prediction_id=pred_row.id, class_id=cid, score=score))

        db.session.bulk_save_objects(score_rows)
        db.session.commit()
        if is_shared_account():
            remember_photo(pred_row.id)

        return render_template(
            'prediction.html',
            success=True,
            disease=display_class,
            kind=result_kind(display_class),
            confidence=f"{top_confidence * 100:.2f}%",
            confidence_raw=top_confidence,          # raw float for JS animation
            all_predictions=all_predictions,        # list of (name, pct) for breakdown bars
            prediction_id=pred_row.id,
            image_path=image_url,
            class_names=class_names,
        )

    except Exception:
        current_app.logger.exception('The photo could not be analysed')
        db.session.rollback()
        return _refuse_photo('Something went wrong while analysing the photo. Please try again later.', 500)


@pred_bp.route('/history', methods=['GET'])
@login_required
def history():
    page = request.args.get('page', 1, type=int) or 1
    per_page = 10

    base_q = own_predictions()
    q = base_q.order_by(models.Prediction.created_at.desc())

    total = q.count()
    total_pages = math.ceil(total / per_page) if total else 1
    page = max(1, min(page, total_pages))

    items = q.offset((page - 1) * per_page).limit(per_page).all()

    pagination = {
        'page': page,
        'per_page': per_page,
        'total': total,
        'total_pages': total_pages,
        'has_prev': page > 1,
        'has_next': page < total_pages,
    }

    per_class = base_q.with_entities(
        models.Prediction.predicted_class, func.count()).group_by(models.Prediction.predicted_class)
    counts = {'healthy': 0, 'disease': 0, 'unknown': 0}
    for name, number in per_class:
        counts[result_kind(name)] += number
    avg_conf_raw = base_q.with_entities(func.avg(models.Prediction.confidence)).scalar() or 0.0

    history_stats = {
        'total': total,
        **counts,
        'avg_conf': round(float(avg_conf_raw) * 100, 1) if total else 0.0,
    }

    return render_template('history.html', items=items, pagination=pagination, history_stats=history_stats,
                           result_kind=result_kind, shared_account=is_shared_account())


@pred_bp.route('/feedback', methods=['POST'])
@login_required
def submit_feedback():
    target = _feedback_redirect_target()
    prediction_id = request.form.get('prediction_id', type=int)
    is_corrected = request.form.get('is_corrected') == 'true'
    corrected_label = request.form.get('corrected_label', '').strip()
    note = request.form.get('note', '').strip()

    pred = models.Prediction.query.get_or_404(prediction_id)
    may_correct_others = current_user.role == 'admin' and not is_demo_admin()
    is_own = own_predictions().filter_by(id=pred.id).first() is not None
    if not is_own and not may_correct_others:
        flash('You are not allowed to submit feedback for this prediction.', 'error')
        return redirect(target)

    if is_corrected and not corrected_label:
        flash('Corrected label is required when prediction is wrong.', 'error')
        return redirect(target)

    fb = models.Feedback(
        corrected_label=corrected_label if is_corrected else pred.predicted_class,
        is_corrected=is_corrected,
        note=note,
        prediction_id=pred.id,
        user_id=current_user.id,
    )
    db.session.add(fb)
    db.session.commit()

    flash('Feedback submitted. Thank you!', 'success')
    return redirect(target)