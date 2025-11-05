def get_default_workflows(workflow_type: str = '1'):
   smart_match_workflow = {}
   smart_match_workflow['1'] = {
      "smart_match": {
         "stage_order": 0,
         "stage_title": "Smart Match",
         "stage_count": 0,
         "stage_status": [
            {
               "stage_status_order": 1,
               "stage_status_id": "smart_match_in_progress",
               "stage_status_title": "Smart Match in Progress",
               "stage_status_type": "in_process"
            },
            {
               "stage_status_order": 2,
               "stage_status_id": "smart_match_failure",
               "stage_status_title": "Smart Match Failure",
               "stage_status_type": "error"
            },
            {
               "stage_status_order": 3,
               "stage_status_id": "smart_match_success",
               "stage_status_title": "Smart Match Success",
               "stage_status_type": "success",
               "exit_stage": "Y"
            }
         ]
      }
   }

   volunteer_workflow = {}
   volunteer_workflow['1'] = {
      "in_contact": {
         "stage_order": 1,
         "stage_title": "In Contact",
         "stage_count": 0,
         "stage_status": [
            {
               "stage_status_order": 1,
               "stage_status_id": "contact_not_started",
               "stage_status_title": "Contact Not Started",
               "stage_status_type": "not_started",
               "init_stage": "Y"
            },
            {
               "stage_status_order": 2,
               "stage_status_id": "contact_in_progress",
               "stage_status_title": "Contact in Progress",
               "stage_status_type": "in_process"
            },
            {
               "stage_status_order": 3,
               "stage_status_id": "contact_failure",
               "stage_status_title": "Contact Failure",
               "stage_status_type": "error"
            },
            {
               "stage_status_order": 4,
               "stage_status_id": "contact_success",
               "stage_status_title": "Contact Success",
               "stage_status_type": "success",
               "exit_stage": "Y"
            }
         ]
      },
      "in_consultation": {
         "stage_order": 2,
         "stage_title": "In Consultation",
         "stage_count": 0,
         "stage_status": [
            {
               "stage_status_order": 1,
               "stage_status_id": "consultation_not_started",
               "stage_status_title": "Consultation Not Started",
               "stage_status_type": "not_started",
               "init_stage": "Y"
            },
            {
               "stage_status_order": 2,
               "stage_status_id": "consultation_in_progress",
               "stage_status_title": "Consultation in Progress",
               "stage_status_type": "in_process"
            },
            {
               "stage_status_order": 3,
               "stage_status_id": "consultation_failure",
               "stage_status_title": "Consultation Failure",
               "stage_status_type": "error"
            },
            {
               "stage_status_order": 4,
               "stage_status_id": "consultation_success",
               "stage_status_title": "Consultation Success",
               "stage_status_type": "success",
               "exit_stage": "Y"
            }
         ]
      },
      "informed_consent": {
         "stage_order": 3,
         "stage_title": "Informed Consent",
         "stage_count": 0,
         "stage_status": [
            {
               "stage_status_order": 1,
               "stage_status_id": "informed_consent_not_started",
               "stage_status_title": "Informed Consent Not Started",
               "stage_status_type": "not_started",
               "init_stage": "Y"
            },
            {
               "stage_status_order": 2,
               "stage_status_id": "informed_consent_in_progress",
               "stage_status_title": "Informed Consent in Progress",
               "stage_status_type": "in_process"
            },
            {
               "stage_status_order": 3,
               "stage_status_id": "informed_consent_failure",
               "stage_status_title": "Informed Consent Failure",
               "stage_status_type": "error"
            },
            {
               "stage_status_order": 4,
               "stage_status_id": "informed_consent_success",
               "stage_status_title": "Informed Consent Success",
               "stage_status_type": "success",
               "exit_stage": "Y"
            }
         ]
      },
      "prescreening": {
         "stage_order": 4,
         "stage_title": "Pre-Screening",
         "stage_count": 0,
         "stage_status": [
            {
               "stage_status_order": 1,
               "stage_status_id": "prescreening_not_started",
               "stage_status_title": "Pre-Screening Not Started",
               "stage_status_type": "not_started",
               "init_stage": "Y"
            },
            {
               "stage_status_order": 2,
               "stage_status_id": "prescreening_in_progress",
               "stage_status_title": "Pre-Screening in Progress",
               "stage_status_type": "in_process"
            },
            {
               "stage_status_order": 3,
               "stage_status_id": "prescreening_failure",
               "stage_status_title": "Pre-Screening Failure",
               "stage_status_type": "error"
            },
            {
               "stage_status_order": 4,
               "stage_status_id": "prescreening_success",
               "stage_status_title": "Pre-Screening Success",
               "stage_status_type": "success",
               "exit_stage": "Y"
            }
         ]
      },
      "enrollment": {
         "stage_order": 5,
         "stage_title": "Enrollment",
         "stage_count": 0,
         "stage_status": [
            {
               "stage_status_order": 1,
               "stage_status_id": "enrollment_not_started",
               "stage_status_title": "Enrollment Not Started",
               "stage_status_type": "not_started",
               "init_stage": "Y"
            },
            {
               "stage_status_order": 2,
               "stage_status_id": "enrollment_in_progress",
               "stage_status_title": "Enrollment in Progress",
               "stage_status_type": "in_process"
            },
            {
               "stage_status_order": 3,
               "stage_status_id": "enrollment_failure",
               "stage_status_title": "Enrollment Failure",
               "stage_status_type": "error"
            },
            {
               "stage_status_order": 4,
               "stage_status_id": "enrollment_success",
               "stage_status_title": "Enrollment Success",
               "stage_status_type": "success",
               "exit_stage": "Y"
            }
         ]
      }
   }

   return smart_match_workflow[workflow_type], volunteer_workflow[workflow_type]
