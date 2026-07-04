from flask import Blueprint, request, render_template, redirect, url_for, flash, current_app, jsonify, g
import os
import pandas as pd
from routes.auth import login_required
from services.dataset_service import DatasetService

datasets_bp = Blueprint('datasets', __name__, url_prefix='/datasets')

@datasets_bp.route('/')
@login_required
def list_datasets():
    datasets = DatasetService.get_user_datasets(g.user.id)
    return render_template('datasets/list.html', datasets=datasets)

@datasets_bp.route('/upload', methods=['POST'])
@login_required
def upload_dataset():
    if 'files' not in request.files:
        flash("No file part", "danger")
        return redirect(url_for('datasets.list_datasets'))
        
    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        flash("No selected file(s)", "danger")
        return redirect(url_for('datasets.list_datasets'))
        
    uploaded_count = 0
    errors = []
    
    for file in files:
        if file and file.filename.lower().endswith('.csv'):
            dataset, error = DatasetService.save_dataset(
                file=file,
                original_name=file.filename,
                user_id=g.user.id,
                upload_folder=current_app.config['UPLOAD_FOLDER']
            )
            if error:
                errors.append(f"{file.filename}: {error}")
            else:
                uploaded_count += 1
        else:
            errors.append(f"{file.filename}: Only CSV files are supported.")
            
    if uploaded_count > 0:
        flash(f"Successfully uploaded {uploaded_count} dataset(s).", "success")
    if errors:
        for err in errors:
            flash(err, "danger")
            
    return redirect(url_for('datasets.list_datasets'))

@datasets_bp.route('/delete/<int:dataset_id>', methods=['POST'])
@login_required
def delete_dataset(dataset_id):
    success, error = DatasetService.delete_dataset(dataset_id, g.user.id)
    if error:
        flash(error, "danger")
    else:
        flash("Dataset deleted successfully.", "success")
    return redirect(url_for('datasets.list_datasets'))

@datasets_bp.route('/rename/<int:dataset_id>', methods=['POST'])
@login_required
def rename_dataset(dataset_id):
    new_name = request.form.get('new_name', '').strip()
    if not new_name:
        flash("Filename cannot be empty.", "danger")
        return redirect(url_for('datasets.list_datasets'))
        
    success, error = DatasetService.rename_dataset(dataset_id, new_name, g.user.id)
    if error:
        flash(error, "danger")
    else:
        flash("Dataset renamed successfully.", "success")
    return redirect(url_for('datasets.list_datasets'))

@datasets_bp.route('/preview/<int:dataset_id>')
@login_required
def preview_dataset(dataset_id):
    dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    if not dataset:
        flash("Dataset not found.", "danger")
        return redirect(url_for('datasets.list_datasets'))
        
    try:
        df = pd.read_csv(dataset.file_path)
        # Limit rows for display performance
        preview_data = df.head(50).to_dict(orient='records')
        columns = df.columns.tolist()
        summary = dataset.get_summary()
        return render_template(
            'datasets/view.html',
            dataset=dataset,
            preview_data=preview_data,
            columns=columns,
            summary=summary
        )
    except Exception as e:
        flash(f"Failed to read dataset: {str(e)}", "danger")
        return redirect(url_for('datasets.list_datasets'))

@datasets_bp.route('/clean/<int:dataset_id>', methods=['GET', 'POST'])
@login_required
def clean_dataset(dataset_id):
    dataset = DatasetService.get_dataset_by_id(dataset_id, g.user.id)
    if not dataset:
        flash("Dataset not found.", "danger")
        return redirect(url_for('datasets.list_datasets'))
        
    if request.method == 'POST':
        options = {
            'remove_duplicates': 'remove_duplicates' in request.form,
            'missing_numeric_strategy': request.form.get('missing_numeric_strategy', 'none'),
            'missing_categorical_strategy': request.form.get('missing_categorical_strategy', 'none'),
            'placeholder_value': request.form.get('placeholder_value', 'Unknown')
        }
        
        success, error = DatasetService.clean_dataset(dataset_id, options, g.user.id)
        if error:
            flash(error, "danger")
        else:
            flash("Dataset cleaned successfully.", "success")
            return redirect(url_for('datasets.preview_dataset', dataset_id=dataset.id))
            
    summary = dataset.get_summary()
    return render_template('datasets/clean.html', dataset=dataset, summary=summary)

@datasets_bp.route('/merge', methods=['GET', 'POST'])
@login_required
def merge_datasets():
    datasets = DatasetService.get_user_datasets(g.user.id)
    
    if request.method == 'POST':
        dataset_ids = [int(i) for i in request.form.getlist('dataset_ids')]
        merge_column = request.form.get('merge_column', '').strip()
        new_name = request.form.get('new_name', '').strip()
        
        if len(dataset_ids) < 2:
            flash("Select at least 2 datasets to merge.", "danger")
            return redirect(url_for('datasets.merge_datasets'))
        if not merge_column:
            flash("Merge column is required.", "danger")
            return redirect(url_for('datasets.merge_datasets'))
        if not new_name:
            flash("Output dataset name is required.", "danger")
            return redirect(url_for('datasets.merge_datasets'))
            
        merged, error = DatasetService.merge_datasets(
            dataset_ids=dataset_ids,
            merge_column=merge_column,
            new_name=new_name,
            user_id=g.user.id,
            upload_folder=current_app.config['UPLOAD_FOLDER']
        )
        
        if error:
            flash(error, "danger")
        else:
            flash("Datasets merged successfully.", "success")
            return redirect(url_for('datasets.list_datasets'))
            
    return render_template('datasets/merge.html', datasets=datasets)

@datasets_bp.route('/compare', methods=['GET', 'POST'])
@login_required
def compare_datasets():
    datasets = DatasetService.get_user_datasets(g.user.id)
    
    if request.method == 'POST':
        dataset_ids = [int(i) for i in request.form.getlist('dataset_ids')]
        if len(dataset_ids) < 2:
            flash("Select at least 2 datasets to compare.", "danger")
            return redirect(url_for('datasets.compare_datasets'))
            
        comparison, error = DatasetService.compare_datasets(dataset_ids, g.user.id)
        if error:
            flash(error, "danger")
        else:
            return render_template('datasets/compare.html', datasets=datasets, comparison=comparison, selected_ids=dataset_ids)
            
    return render_template('datasets/compare.html', datasets=datasets, comparison=None)
