from flask import Blueprint, request, render_template, redirect, url_for, flash, g, send_file, current_app
import os
import io
import pandas as pd
from datetime import datetime
from routes.auth import login_required
from services.dataset_service import DatasetService
from services.ml_service import MLService
from analytics.stats_engine import StatsEngine
from utils.pdf_generator import PDFGenerator

dashboard_bp = Blueprint('dashboard_bp', __name__)

@dashboard_bp.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    datasets = DatasetService.get_user_datasets(g.user.id)
    
    if not datasets:
        flash("No datasets available. Please upload a dataset first.", "warning")
        return render_template('dashboard/index.html', datasets=[], selected_dataset=None, stats=None)
        
    dataset_id = request.args.get('dataset_id', type=int)
    if not dataset_id:
        dataset_id = datasets[0].id
        return redirect(url_for('dashboard_bp.dashboard', dataset_id=dataset_id))
        
    selected_dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    if not selected_dataset:
        flash("Dataset not found.", "danger")
        return redirect(url_for('dashboard_bp.dashboard'))
        
    try:
        df = pd.read_csv(selected_dataset.file_path)
    except Exception as e:
        flash(f"Failed to read dataset: {str(e)}", "danger")
        return render_template('dashboard/index.html', datasets=datasets, selected_dataset=selected_dataset, stats=None)
        
    summary = selected_dataset.get_summary()
    mapping = summary.get('detected_columns', {})
    
    category_col = mapping.get('category_col')
    region_col = mapping.get('region_col')
    date_col = mapping.get('date_col')
    lat_col = mapping.get('lat_col')
    lng_col = mapping.get('lng_col')
    
    categories = []
    if category_col and category_col in df.columns:
        categories = df[category_col].dropna().unique().tolist()
        
    regions = []
    if region_col and region_col in df.columns:
        regions = df[region_col].dropna().unique().tolist()
        
    crime_type_filter = request.args.get('crime_type')
    region_filter = request.args.get('region')
    start_date_filter = request.args.get('start_date')
    end_date_filter = request.args.get('end_date')
    
    df_filtered = df.copy()
    
    if crime_type_filter:
        df_filtered = df_filtered[df_filtered[category_col] == crime_type_filter]
    if region_filter:
        df_filtered = df_filtered[df_filtered[region_col] == region_filter]
    if start_date_filter and date_col:
        df_filtered = df_filtered[pd.to_datetime(df_filtered[date_col], errors='coerce') >= pd.to_datetime(start_date_filter)]
    if end_date_filter and date_col:
        df_filtered = df_filtered[pd.to_datetime(df_filtered[date_col], errors='coerce') <= pd.to_datetime(end_date_filter)]
        
    map_points = []
    if lat_col and lng_col and lat_col in df_filtered.columns and lng_col in df_filtered.columns:
        df_map = df_filtered[[lat_col, lng_col, category_col]].dropna().copy()
        df_map[lat_col] = pd.to_numeric(df_map[lat_col], errors='coerce')
        df_map[lng_col] = pd.to_numeric(df_map[lng_col], errors='coerce')
        df_map.dropna(subset=[lat_col, lng_col], inplace=True)
        
        for _, row in df_map.head(500).iterrows():
            map_points.append({
                'lat': float(row[lat_col]),
                'lng': float(row[lng_col]),
                'category': str(row[category_col])
            })
            
    stats = {}
    stats['total_incidents'] = len(df_filtered)
    
    stats['category_distribution'] = {}
    if category_col and category_col in df_filtered.columns and len(df_filtered) > 0:
        counts = df_filtered[category_col].fillna('Unknown').value_counts().head(10)
        stats['category_distribution'] = {
            str(k): {'count': int(v), 'percentage': round((int(v) / len(df_filtered)) * 100, 2)}
            for k, v in counts.items()
        }
        
    stats['region_distribution'] = {}
    if region_col and region_col in df_filtered.columns and len(df_filtered) > 0:
        counts = df_filtered[region_col].fillna('Unknown').value_counts().head(10)
        stats['region_distribution'] = {
            str(k): {'count': int(v), 'percentage': round((int(v) / len(df_filtered)) * 100, 2)}
            for k, v in counts.items()
        }
        
    stats['monthly_trend'] = {}
    stats['hourly_distribution'] = {}
    stats['day_of_week_distribution'] = {}
    if date_col and date_col in df_filtered.columns and len(df_filtered) > 0:
        dates = pd.to_datetime(df_filtered[date_col], errors='coerce').dropna()
        if not dates.empty:
            monthly = dates.dt.to_period('M').value_counts().sort_index().head(24)
            stats['monthly_trend'] = {str(k): int(v) for k, v in monthly.items()}
            
            hourly = dates.dt.hour.value_counts().sort_index()
            stats['hourly_distribution'] = {int(k): int(v) for k, v in hourly.items()}
            
            dow = dates.dt.day_name().value_counts()
            stats['day_of_week_distribution'] = {str(k): int(v) for k, v in dow.items()}
            
    stats['top_category'] = next(iter(stats['category_distribution'].keys()), 'N/A')
    stats['top_region'] = next(iter(stats['region_distribution'].keys()), 'N/A')
    stats['generation_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    models = MLService.get_trained_models(selected_dataset.id)
    
    return render_template(
        'dashboard/index.html',
        datasets=datasets,
        selected_dataset=selected_dataset,
        categories=categories,
        regions=regions,
        stats=stats,
        map_points=map_points,
        models=models,
        filters={
            'crime_type': crime_type_filter,
            'region': region_filter,
            'start_date': start_date_filter,
            'end_date': end_date_filter
        }
    )

@dashboard_bp.route('/dashboard/export/csv', methods=['GET'])
@login_required
def export_csv():
    dataset_id = request.args.get('dataset_id', type=int)
    if not dataset_id:
        return "Dataset ID is required", 400
        
    selected_dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    if not selected_dataset:
        return "Dataset not found", 404
        
    try:
        df = pd.read_csv(selected_dataset.file_path)
    except Exception as e:
        return f"Failed to read dataset: {str(e)}", 500
        
    summary = selected_dataset.get_summary()
    mapping = summary.get('detected_columns', {})
    
    category_col = mapping.get('category_col')
    region_col = mapping.get('region_col')
    date_col = mapping.get('date_col')
    
    crime_type_filter = request.args.get('crime_type')
    region_filter = request.args.get('region')
    start_date_filter = request.args.get('start_date')
    end_date_filter = request.args.get('end_date')
    
    df_filtered = df.copy()
    
    if crime_type_filter:
        df_filtered = df_filtered[df_filtered[category_col] == crime_type_filter]
    if region_filter:
        df_filtered = df_filtered[df_filtered[region_col] == region_filter]
    if start_date_filter and date_col:
        df_filtered = df_filtered[pd.to_datetime(df_filtered[date_col], errors='coerce') >= pd.to_datetime(start_date_filter)]
    if end_date_filter and date_col:
        df_filtered = df_filtered[pd.to_datetime(df_filtered[date_col], errors='coerce') <= pd.to_datetime(end_date_filter)]
        
    output = io.BytesIO()
    # convert dataframe to csv string bytes
    csv_str = df_filtered.to_csv(index=False)
    output.write(csv_str.encode('utf-8'))
    output.seek(0)
    
    return send_file(
        output,
        mimetype='text/csv',
        as_attachment=True,
        download_name=f"filtered_{selected_dataset.original_name}"
    )

@dashboard_bp.route('/dashboard/export/pdf', methods=['GET'])
@login_required
def export_pdf():
    dataset_id = request.args.get('dataset_id', type=int)
    if not dataset_id:
        return "Dataset ID is required", 400
        
    selected_dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    if not selected_dataset:
        return "Dataset not found", 404
        
    try:
        df = pd.read_csv(selected_dataset.file_path)
    except Exception as e:
        return f"Failed to read dataset: {str(e)}", 500
        
    summary = selected_dataset.get_summary()
    mapping = summary.get('detected_columns', {})
    
    category_col = mapping.get('category_col')
    region_col = mapping.get('region_col')
    date_col = mapping.get('date_col')
    
    crime_type_filter = request.args.get('crime_type')
    region_filter = request.args.get('region')
    start_date_filter = request.args.get('start_date')
    end_date_filter = request.args.get('end_date')
    
    df_filtered = df.copy()
    
    if crime_type_filter:
        df_filtered = df_filtered[df_filtered[category_col] == crime_type_filter]
    if region_filter:
        df_filtered = df_filtered[df_filtered[region_col] == region_filter]
    if start_date_filter and date_col:
        df_filtered = df_filtered[pd.to_datetime(df_filtered[date_col], errors='coerce') >= pd.to_datetime(start_date_filter)]
    if end_date_filter and date_col:
        df_filtered = df_filtered[pd.to_datetime(df_filtered[date_col], errors='coerce') <= pd.to_datetime(end_date_filter)]
        
    stats = {}
    stats['total_incidents'] = len(df_filtered)
    
    stats['category_distribution'] = {}
    if category_col and category_col in df_filtered.columns and len(df_filtered) > 0:
        counts = df_filtered[category_col].fillna('Unknown').value_counts().head(10)
        stats['category_distribution'] = {
            str(k): {'count': int(v), 'percentage': round((int(v) / len(df_filtered)) * 100, 2)}
            for k, v in counts.items()
        }
        
    stats['region_distribution'] = {}
    if region_col and region_col in df_filtered.columns and len(df_filtered) > 0:
        counts = df_filtered[region_col].fillna('Unknown').value_counts().head(10)
        stats['region_distribution'] = {
            str(k): {'count': int(v), 'percentage': round((int(v) / len(df_filtered)) * 100, 2)}
            for k, v in counts.items()
        }
        
    stats['top_category'] = next(iter(stats['category_distribution'].keys()), 'N/A')
    stats['top_region'] = next(iter(stats['region_distribution'].keys()), 'N/A')
    stats['generation_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    models = MLService.get_trained_models(selected_dataset.id)
    
    pdf_stream = PDFGenerator.generate_crime_report(selected_dataset.original_name, stats, models)
    
    return send_file(
        pdf_stream,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"crime_report_{selected_dataset.id}.pdf"
    )
