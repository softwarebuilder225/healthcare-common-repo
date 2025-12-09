def calculate_smart_match_score(sm_detail_dic: dict):
    sm_info = {
        'org_id'                    : sm_detail_dic.get('org_id'),
        'volunteer_id'              : sm_detail_dic.get('volunteer_id'),
        'trial_id'                    : sm_detail_dic.get('trial_id'),
    }

    missing_keys = [key for key, value in sm_info.items() if value is None]
    if missing_keys:
        error_message = f"Error: The following keys have None values: {', '.join(missing_keys)}"
        return error_message

    # First check conditions for gender, minimum_age, and maximum_age
    sm_basic_categories = ['gender', 'minimum_age', 'maximum_age']
    for category in sm_basic_categories:
        if category in sm_detail_dic and sm_detail_dic.get(category,{}).get('verified') == 'unmet':
            return {
                **sm_info,
                'smart_match_final_exclusion_met'   : True,
                'smart_match_score'                 : -100,
                'status_smart_match_final'          : 'unmet'
            }
    
    # Get all criteria excluding basic categories
    exclusion_criteria = sm_detail_dic.get('exclusion', [])
    inclusion_criteria = sm_detail_dic.get('inclusion', [])

    # if any criteria is unprocessed then return unprocessed
    if any(item.get('match') == 'unprocessed' and item.get('verified') in ['not-verified', None] and item.get('criteria_weight') != 0 for item in exclusion_criteria + inclusion_criteria):
        return {
            **sm_info,
            'smart_match_final_exclusion_met': False,
            'smart_match_score': -1,
            'status_smart_match_final': 'unprocessed'
        }

    # First, determine effective match values by using verified to override match
    for item in exclusion_criteria + inclusion_criteria:
        if item['verified'] in ['met', 'unmet', 'undetermined']:
            item['effective_match'] = item['verified']
        else:
            item['effective_match'] = item['match']
    
    # Update exclusion_met flags based on rules
    for item in exclusion_criteria:
        if item['verified'] == 'met':
            item['exclusion_met'] = True
        elif item['verified'] in ['not-verified', None] and item['match'] == 'met':
            item['exclusion_met'] = True
        else:
            item['exclusion_met'] = False

    exclusion_criteria_met = any(item['exclusion_met'] for item in exclusion_criteria)
    
    if exclusion_criteria_met:
        # Calculate exclusion score with weights
        sum_total_exclusion = sum(1 if item['criteria_weight'] is None else item['criteria_weight'] for item in exclusion_criteria)
        
        sum_undetermined_exclusion = 0.5 * sum(
            1 if item['criteria_weight'] is None else item['criteria_weight']
            for item in exclusion_criteria 
            if item['effective_match'] == 'undetermined'
        )
        
        sum_met_exclusion = sum_undetermined_exclusion + sum(
            1 if item['criteria_weight'] is None else item['criteria_weight']
            for item in exclusion_criteria 
            if item['effective_match'] == 'met'
        )
        
        if sum_total_exclusion == 0:
            smart_match_score = 0
        else:
            smart_match_score = (-1) * round((sum_met_exclusion/sum_total_exclusion) * 100)
    
    else:
        # Calculate inclusion score with weights
        sum_total_inclusion = sum(1 if item['criteria_weight'] is None else item['criteria_weight']
                                for item in inclusion_criteria)
        
        sum_undetermined_inclusion = 0.5 * sum(
            1 if item['criteria_weight'] is None else item['criteria_weight']
            for item in inclusion_criteria 
            if item['effective_match'] == 'undetermined'
        )
        
        sum_met_inclusion = sum_undetermined_inclusion + sum(
            1 if item['criteria_weight'] is None else item['criteria_weight']
            for item in inclusion_criteria 
            if item['effective_match'] == 'met'
        )
        
        if sum_total_inclusion == 0:
            smart_match_score = 0
        else:
            smart_match_score = round((sum_met_inclusion/sum_total_inclusion) * 100)
    
    # Combine all criteria for status determination
    all_criteria = exclusion_criteria + inclusion_criteria
    for category in sm_basic_categories:
        if category in sm_detail_dic:
            all_criteria.append(sm_detail_dic[category])
    
    # Determine status_smart_match_final based on effective_match values
    if any(item.get('effective_match', item.get('verified', item.get('match'))) == 'unmet' for item in all_criteria):
        status_smart_match_final = 'unmet'
    elif all(item.get('effective_match', item.get('verified', item.get('match'))) == 'met' for item in all_criteria):
        status_smart_match_final = 'met'
    else:
        status_smart_match_final = 'undetermined'
    
    smart_match_final_exclusion_met = exclusion_criteria_met
    
    return {
        **sm_info,
        'smart_match_final_exclusion_met': smart_match_final_exclusion_met,
        'smart_match_score': smart_match_score,
        'status_smart_match_final': status_smart_match_final
    }


def get_criteria_weight_mapping(criteria_weight_category):

    criteria_weight = None

    if criteria_weight_category.lower() == 'highest':
        criteria_weight = 1.0
    elif criteria_weight_category.lower() == 'high':
        criteria_weight = 0.75
    elif criteria_weight_category.lower() == 'medium':
        criteria_weight = 0.5
    elif criteria_weight_category.lower() == 'low':
        criteria_weight = 0.25
    elif criteria_weight_category.lower() == 'lowest':
        criteria_weight = 0

    return criteria_weight


def get_criteria_weight_category(criteria_weight):
    if criteria_weight is None:
        criteria_weight_category = 'highest'
    elif criteria_weight <= 0.01:
        criteria_weight_category = 'lowest'
    elif criteria_weight <= 0.25:
        criteria_weight_category = 'low'
    elif criteria_weight <= 0.5:
        criteria_weight_category = 'medium'
    elif criteria_weight <= 0.75:
        criteria_weight_category = 'high'
    else:
        criteria_weight_category = 'highest'
    return criteria_weight_category
