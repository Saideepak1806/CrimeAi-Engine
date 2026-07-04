from flask import Blueprint, request, render_template, redirect, url_for, flash, current_app, g, jsonify
from routes.auth import login_required
from services.dataset_service import DatasetService
from services.ml_service import MLService
from analytics.probabilistic_engine import ProbabilisticEngine

prediction_bp = Blueprint('prediction', __name__, url_prefix='/prediction')

@prediction_bp.route('/', methods=['GET', 'POST'])
@login_required
def run_prediction():
    datasets = DatasetService.get_user_datasets(g.user.id)
    
    if not datasets:
        flash("No datasets available. Please upload a dataset first.", "warning")
        return render_template('prediction/view.html', datasets=[], selected_dataset=None, models=[], probabilistic=None)
        
    dataset_id = request.args.get('dataset_id', type=int)
    if not dataset_id and datasets:
        dataset_id = datasets[0].id
        return redirect(url_for('prediction.run_prediction', dataset_id=dataset_id))
        
    selected_dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    if not selected_dataset:
        flash("Dataset not found.", "danger")
        return redirect(url_for('prediction.run_prediction'))
        
    models = MLService.get_trained_models(dataset_id)
    
    prob_data = None
    try:
        summary = selected_dataset.get_summary()
        mapping = summary.get('detected_columns', {})
        prob_data = ProbabilisticEngine.calculate_probabilistic_metrics(selected_dataset.file_path, mapping)
    except Exception as e:
        flash(f"Failed to generate probabilistic metrics: {str(e)}", "danger")
        
    return render_template(
        'prediction/view.html',
        datasets=datasets,
        selected_dataset=selected_dataset,
        models=models,
        probabilistic=prob_data,
        prediction_result=None
    )

@prediction_bp.route('/train', methods=['POST'])
@login_required
def train_model():
    dataset_id = request.form.get('dataset_id', type=int)
    model_type = request.form.get('model_type', '').strip()
    
    if not dataset_id or not model_type:
        flash("Dataset and Model Type are required for training.", "danger")
        return redirect(url_for('prediction.run_prediction'))
        
    options = {
        'use_pca': 'use_pca' in request.form,
        'pca_components': request.form.get('pca_components', 2, type=int),
        'n_clusters': request.form.get('n_clusters', 5, type=int)
    }
    
    trained_model, error = MLService.train_model(
        dataset_id=dataset_id,
        model_type=model_type,
        options=options,
        user_id=g.user.id,
        models_folder=current_app.config['TRAINED_MODELS_FOLDER']
    )
    
    if error:
        flash(error, "danger")
    else:
        flash(f"Successfully trained {model_type} model!", "success")
        
    return redirect(url_for('prediction.run_prediction', dataset_id=dataset_id))

@prediction_bp.route('/predict', methods=['POST'])
@login_required
def make_prediction():
    model_id = request.form.get('model_id', type=int)
    dataset_id = request.form.get('dataset_id', type=int)
    
    if not model_id:
        flash("Select a trained model to perform predictions.", "danger")
        return redirect(url_for('prediction.run_prediction', dataset_id=dataset_id))
        
    input_data = {
        'hour': request.form.get('hour', 12, type=int),
        'day_of_week': request.form.get('day_of_week', 0, type=int),
        'month': request.form.get('month', 1, type=int),
        'latitude': request.form.get('latitude', 0.0, type=float),
        'longitude': request.form.get('longitude', 0.0, type=float),
        'region': request.form.get('region', '').strip()
    }
    
    result, error = MLService.predict(model_id, input_data, g.user.id)
    if error:
        flash(error, "danger")
        return redirect(url_for('prediction.run_prediction', dataset_id=dataset_id))
        
    datasets = DatasetService.get_user_datasets(g.user.id)
    selected_dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    models = MLService.get_trained_models(dataset_id)
    
    prob_data = None
    try:
        summary = selected_dataset.get_summary()
        mapping = summary.get('detected_columns', {})
        prob_data = ProbabilisticEngine.calculate_probabilistic_metrics(selected_dataset.file_path, mapping)
    except Exception as e:
        pass
        
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
    
    display_inputs = {
        'Time': f"{input_data['hour']}:00",
        'Day': days[input_data['day_of_week']],
        'Month': months[input_data['month'] - 1],
        'Latitude': input_data['latitude'],
        'Longitude': input_data['longitude'],
        'Region': input_data['region'] or 'N/A'
    }
    
    selected_model = next((m for m in models if m.id == model_id), None)
    
    return render_template(
        'prediction/view.html',
        datasets=datasets,
        selected_dataset=selected_dataset,
        models=models,
        probabilistic=prob_data,
        prediction_result=result,
        display_inputs=display_inputs,
        selected_model=selected_model
    )
