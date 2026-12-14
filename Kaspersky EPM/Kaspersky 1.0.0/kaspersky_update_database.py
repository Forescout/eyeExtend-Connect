import logging


response = {}

try:
    result = kaspersky_lib.kaspersky_run_action_task(params, ssl_verify, "update_database")
    response["succeeded"] = result["succeeded"]
    logging.debug("Kaspersky update database task %s submitted.", result["task_id"])
except Exception as e:
    response["succeeded"] = False
    response["troubleshooting"] = "Could not run Kaspersky update database task: {}".format(e)
    logging.debug("kaspersky update database action failed: %s", e)
