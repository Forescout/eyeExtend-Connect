import logging


response = {}

try:
    result = kaspersky_lib.kaspersky_run_action_task(params, ssl_verify, "full_scan")
    response["succeeded"] = result["succeeded"]
    logging.debug("Kaspersky full scan task %s submitted.", result["task_id"])
except Exception as e:
    response["succeeded"] = False
    response["troubleshooting"] = "Could not run Kaspersky full scan task: {}".format(e)
    logging.debug("kaspersky full scan action failed: %s", e)
