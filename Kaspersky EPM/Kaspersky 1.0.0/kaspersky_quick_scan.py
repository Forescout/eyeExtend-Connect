import logging


response = {}

try:
    result = kaspersky_lib.kaspersky_run_action_task(params, ssl_verify, "quick_scan")
    response["succeeded"] = result["succeeded"]
    logging.debug("Kaspersky quick scan task %s submitted.", result["task_id"])
except Exception as e:
    response["succeeded"] = False
    response["troubleshooting"] = "Could not run Kaspersky quick scan task: {}".format(e)
    logging.debug("kaspersky quick scan action failed: %s", e)
