from flask import Blueprint, request, render_template, redirect, url_for, flash, g
from routes.auth import login_required
from services.dataset_service import DatasetService
from analytics.stats_engine import StatsEngine

analytics_bp = Blueprint('analytics', __name__, url_prefix='/analytics')

@analytics_bp.route('/', methods=['GET'])
@login_required
def view_analytics():
    datasets = DatasetService.get_user_datasets(g.user.id)
    
    if not datasets:
        flash("No datasets available. Please upload a dataset first.", "warning")
        return render_template('analytics/view.html', datasets=[], selected_dataset=None, analytics=None)
        
    dataset_id = request.args.get('dataset_id', type=int)
    selected_dataset = None
    analytics_data = None
    
    if dataset_id:
        selected_dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
        if not selected_dataset:
            flash("Selected dataset not found.", "danger")
            return redirect(url_for('analytics.view_analytics'))
            
        try:
            summary = selected_dataset.get_summary()
            mapping = summary.get('detected_columns', {})
            analytics_data = StatsEngine.get_basic_analytics(selected_dataset.file_path, mapping)
        except Exception as e:
            flash(f"Failed to generate analytics: {str(e)}", "danger")
            
    elif datasets:
        return redirect(url_for('analytics.view_analytics', dataset_id=datasets[0].id))
        
    return render_template(
        'analytics/view.html',
        datasets=datasets,
        selected_dataset=selected_dataset,
        analytics=analytics_data
    )
