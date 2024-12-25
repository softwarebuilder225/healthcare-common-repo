



def create_lambda_batches(total_records, 
                          max_records_per_worker=500, 
                          max_workers_per_trigger=100, 
                          max_triggers_per_main=10):
    
    # Maximum number of records that can be processed by the system
    max_total_records = max_records_per_worker * max_workers_per_trigger * max_triggers_per_main
    
    # Limit the total records to the maximum capacity
    if total_records > max_total_records:
        print(f"Total records ({total_records}) exceed the maximum capacity ({max_total_records}). Limiting to {max_total_records}.")
        total_records = max_total_records
    
    # Calculate the total number of worker lambdas needed
    num_worker_lambdas = (total_records + max_records_per_worker - 1) // max_records_per_worker  # Ceiling division
    
    # Calculate the total number of trigger lambdas needed
    num_trigger_lambdas = (num_worker_lambdas + max_workers_per_trigger - 1) // max_workers_per_trigger  # Ceiling division
    
    # Ensure we don't exceed the maximum allowed number of trigger lambdas
    num_trigger_lambdas = min(num_trigger_lambdas, max_triggers_per_main)
    
    # Ensure the number of worker lambdas is within the capacity of the trigger lambdas
    num_worker_lambdas = min(num_worker_lambdas, max_workers_per_trigger * num_trigger_lambdas)
    
    # Initialize lists to hold batch assignments
    worker_batches = []  # List of batches of records for each worker lambda
    trigger_batches = []  # List of batches of workers for each trigger lambda
    
    # Distribute records across worker lambdas
    for worker_idx in range(num_worker_lambdas):
        start_idx = worker_idx * max_records_per_worker
        end_idx = min(start_idx + max_records_per_worker, total_records)
        worker_batches.append(list(range(start_idx, end_idx)))  # Assign record indices to this worker
    
    # Distribute worker lambdas across trigger lambdas
    for trigger_idx in range(num_trigger_lambdas):
        start_idx = trigger_idx * max_workers_per_trigger
        end_idx = min(start_idx + max_workers_per_trigger, num_worker_lambdas)
        trigger_batches.append(worker_batches[start_idx:end_idx])  # Assign workers to this trigger
    
    return trigger_batches, worker_batches, total_records
