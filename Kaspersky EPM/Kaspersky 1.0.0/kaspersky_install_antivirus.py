import logging


response = {}

try:
    result = kaspersky_lib.kaspersky_run_action_task(params, ssl_verify, "install_antivirus")
    response["succeeded"] = result["succeeded"]
    logging.debug("Kaspersky install antivirus task %s submitted.", result["task_id"])
except Exception as e:
    response["succeeded"] = False
    response["troubleshooting"] = "Could not run Kaspersky install antivirus task: {}".format(e)
    logging.debug("kaspersky install antivirus action failed: %s", e)
