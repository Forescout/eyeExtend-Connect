## About the app

The Kaspersky Connect app integrates Forescout with Kaspersky Security Center (KSC) through the KSC Open API.

### Capabilities
- Discover endpoints managed by KSC and retrieve their Kaspersky Host IDs.
- Check antivirus installation, real-time protection and the last antivirus update.
- Check Network Agent installation, running status and last reported contact.
- Identify endpoints with uncured threats using the Kaspersky Uncured Count property.
- Submit KSC tasks to install antivirus, update databases or run a quick or full scan.

### Tested on:
- Kaspersky Connect app 1.0.0 by Wael Fageir (local package and policy checks)
- Kaspersky Security Center Administration Server 15.1.0.22239 (reported lab environment)

### Configuration

#### Kaspersky Security Center Side
- Allow the assigned Forescout appliance to reach the KSC Open API over HTTPS.
- Use an account that can read the required devices and tasks. Grant permission to run only the tasks you intend to use.
- Verify each task's targets in KSC and note its numeric ID or exact display name.

#### Forescout Connect App Side
Import Kaspersky_connect_app.zip in Options > Connect. Add a system description, assign the appliance and configure a proxy if required. Select Apply, Test and then Start.

| Option                                   | Comment                                      |
|:-----------------------------------------|:-------------------------------------------  |
| Server Address                           | KSC server hostname or IP address. |
| Server Port                              | HTTPS API port. Default: 13299. |
| Username                                 | KSC or Windows account. |
| Password                                 | Password for the account. |
| Domain                                   | Windows domain, if required. |
| Internal KSC User                        | Select for an internal KSC account. |
| Virtual Server                           | Virtual Administration Server name, if used. |
| Request Timeout (seconds)                | Default: 10 seconds per request. |
| Request Retries                          | Default: 3 retries. |
| Verify Server Certificate                | Off by default. Enable after configuring trust for the KSC server certificate. |
| Authorization refresh interval (in minutes) | Default: 30 minutes. |
| Discovery Frequency (in minutes)         | Default: 240 minutes. |
| Number of API queries per second         | Default: 100. |
| Poll Page Size                           | Default: 100 endpoints per page. |
| Poll Page Range                          | Enter a range such as 1-5 or leave blank for all pages. |
| KSC Host Filter                          | Optional KSC search filter for discovery. |
| Install Antivirus Task ID or Exact Name  | KSC task that deploys endpoint protection. |
| Update Database Task ID or Exact Name    | KSC task that updates antivirus databases. |
| Quick Scan Task ID or Exact Name         | KSC quick scan task. |
| Full Scan Task ID or Exact Name          | KSC full scan task. |

### Available Properties and Actions

| Property                                 | Comment                                      |
|:-----------------------------------------|:-------------------------------------------  |
| Kaspersky Host ID                        | Unique device identifier in KSC. |
| Kaspersky Hostname                       | Device name reported by KSC. |
| Kaspersky FQDN                           | Fully qualified domain name. |
| Kaspersky IP Address                     | Endpoint IP address. |
| Kaspersky Operating System               | Endpoint operating system. |
| Kaspersky Logged-in User                 | User reported by KSC. |
| Kaspersky Group ID                       | KSC administration group identifier. |
| Kaspersky Group Full Name                | KSC administration group path. |
| Kaspersky Windows Domain Type            | Windows domain type reported by KSC. |
| Kaspersky Network Agent Installed        | Whether the Network Agent is installed. |
| Kaspersky Network Agent Running          | Whether KSC reports the agent as alive. |
| Kaspersky Network Agent Version          | Installed Network Agent version. |
| Kaspersky AV Installed                   | Whether KSC product and protection data indicate antivirus is installed. |
| Kaspersky AV Running                     | Yes only when real-time protection is Running. |
| Kaspersky Realtime Protection Status     | Detailed real-time protection state. |
| Kaspersky Antivirus Version              | Antivirus application version. |
| Kaspersky Last Connection Time           | Last agent connection, or last device visibility if unavailable. |
| Kaspersky Last Antivirus Update Date     | When the endpoint last updated its antivirus. |
| Kaspersky Database Release Date          | Release date of the antivirus databases on the endpoint. |
| Kaspersky Last Full Scan                 | Last reported full scan time. |
| Kaspersky Threat Count                   | Number of detections reported by KSC. |
| Kaspersky Uncured Count                  | Number of items KSC reports as uncured. |
| Kaspersky Device Status                  | Overall device status in KSC. |
| Kaspersky License Status                 | License status based on the reported expiration date. |
| Kaspersky License Expiration             | License expiration date. |
| Kaspersky Reboot Required                | Whether the endpoint requires a restart. |
| Kaspersky Reboot Request Reason          | Reason for the restart request. |
| Kaspersky Reboot Request Time            | When the restart was requested. |
| Kaspersky Product Name                   | Product identified by KSC. |
| Kaspersky Product Version                | Product version reported by KSC. |

| Action                                   | Comment                                      |
|:-----------------------------------------|:-------------------------------------------  |
| Install Kaspersky Antivirus              | Submit the configured deployment task. |
| Update Kaspersky Database                | Submit the configured database update task. |
| Launch Kaspersky Quick Scan              | Submit the configured quick scan task. |
| Launch Kaspersky Full Scan               | Submit the configured full scan task. |

> [!CAUTION]
> A KSC task can run on all its configured targets, not just the endpoint selected in Forescout. Check the target list before running it. Success means KSC accepted the request. Check completion in KSC.

### Policy templates

- 1. Kaspersky - Get Host ID<br>
  In Policy > Add > Kaspersky, create this policy first. Select P-iwindows in Scope and verify the Add to Group target.<br>
  Endpoints with a Kaspersky Host ID temporarily join P-Kapsersky host ID Obtained. Policies 2-5 require membership in this group and a Kaspersky Host ID.
- 2. Kaspersky - Antivirus Status<br>
  Check running status and the last endpoint update. A running endpoint without a confirmed update in the last 14 days is not up to date.
- 3. Kaspersky - Network Agent Status<br>
  Identify agents that are running, installed but not reported running, or not installed.
- 4. Kaspersky - Network Agent Connection Status<br>
  Check whether an installed agent has a reported contact within 24 hours. This is not a live connection test.
- 5. Kaspersky - Infected Devices<br>
  Check Kaspersky Uncured Count only. A positive count flags the endpoint. Zero means no uncured items were reported. A missing count is Irresolvable.
