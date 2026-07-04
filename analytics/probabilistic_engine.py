import pandas as pd
import numpy as np

class ProbabilisticEngine:
    @staticmethod
    def calculate_probabilistic_metrics(file_path, mapping):
        """
        Computes Bayesian and conditional probabilities, risk estimation, 
        and category probability distributions.
        """
        df = pd.read_csv(file_path)
        
        category_col = mapping.get('category_col')
        region_col = mapping.get('region_col')
        date_col = mapping.get('date_col')
        
        results = {
            'bayesian_region_category': {}, # P(C|R) computed via Bayes' theorem components
            'conditional_hour_category': {},   # P(C|Hour)
            'conditional_day_category': {},    # P(C|Day)
            'risk_estimation': {},             # Risk score per region (1-10 scale)
            'total_incidents': len(df)
        }
        
        if not category_col or category_col not in df.columns:
            return results
            
        # Prior probability of each crime class P(C)
        class_counts = df[category_col].fillna('Unknown').value_counts()
        total_records = len(df)
        p_c = (class_counts / total_records).to_dict()
        
        # 1. P(Category | Region) via Bayes' Theorem
        # P(C | R) = P(R | C) * P(C) / P(R)
        if region_col and region_col in df.columns:
            region_counts = df[region_col].fillna('Unknown').value_counts()
            p_r = (region_counts / total_records).to_dict()
            
            # Group by region and category to get joint counts
            joint_counts = df.groupby([region_col, category_col]).size().unstack(fill_value=0)
            
            # Compute Risk Estimation (Relative risk scaled 1-10)
            max_incidents_in_region = region_counts.max() if not region_counts.empty else 1
            for reg, count in region_counts.items():
                # Scale between 1 and 10
                risk_score = round(1 + 9 * (count / max_incidents_in_region), 2)
                results['risk_estimation'][str(reg)] = {
                    'incident_count': int(count),
                    'risk_score': float(risk_score)
                }
                
            # Bayes P(C | R) calculation
            bayesian_probs = {}
            for reg in joint_counts.index:
                bayesian_probs[str(reg)] = {}
                reg_total = region_counts.get(reg, 0)
                
                if reg_total == 0:
                    continue
                    
                for cat in joint_counts.columns:
                    joint_val = joint_counts.loc[reg, cat]
                    
                    # Direct conditional: P(C=cat | R=reg) = joint_val / reg_total
                    p_c_given_r = joint_val / reg_total
                    
                    # Let's also compute the Bayes components for presentation:
                    # P(R=reg | C=cat) = joint_val / N(C=cat)
                    cat_total = class_counts.get(cat, 0)
                    p_r_given_c = (joint_val / cat_total) if cat_total > 0 else 0.0
                    
                    bayesian_probs[str(reg)][str(cat)] = {
                        'p_c_given_r': round(float(p_c_given_r), 4),
                        'p_r_given_c': round(float(p_r_given_c), 4),
                        'p_c': round(float(p_c.get(cat, 0)), 4),
                        'p_r': round(float(p_r.get(reg, 0)), 4)
                    }
            results['bayesian_region_category'] = bayesian_probs
            
        # 2. P(Category | Hour) and P(Category | Day of Week)
        if date_col and date_col in df.columns:
            dates = pd.to_datetime(df[date_col], errors='coerce')
            df['temp_hour'] = dates.dt.hour
            df['temp_day'] = dates.dt.day_name()
            
            # Hours
            valid_hours_df = df.dropna(subset=['temp_hour'])
            if not valid_hours_df.empty:
                hour_counts = valid_hours_df['temp_hour'].value_counts()
                hour_joint = valid_hours_df.groupby(['temp_hour', category_col]).size().unstack(fill_value=0)
                
                hour_probs = {}
                for hr in hour_joint.index:
                    hour_probs[int(hr)] = {}
                    hr_total = hour_counts.get(hr, 0)
                    if hr_total > 0:
                        for cat in hour_joint.columns:
                            hour_probs[int(hr)][str(cat)] = round(float(hour_joint.loc[hr, cat] / hr_total), 4)
                results['conditional_hour_category'] = hour_probs
                
            # Days
            valid_days_df = df.dropna(subset=['temp_day'])
            if not valid_days_df.empty:
                day_counts = valid_days_df['temp_day'].value_counts()
                day_joint = valid_days_df.groupby(['temp_day', category_col]).size().unstack(fill_value=0)
                
                day_probs = {}
                for dy in day_joint.index:
                    day_probs[str(dy)] = {}
                    dy_total = day_counts.get(dy, 0)
                    if dy_total > 0:
                        for cat in day_joint.columns:
                            day_probs[str(dy)][str(cat)] = round(float(day_joint.loc[dy, cat] / dy_total), 4)
                results['conditional_day_category'] = day_probs
                
        return results
