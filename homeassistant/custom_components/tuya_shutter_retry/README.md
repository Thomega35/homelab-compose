# Tuya shutter retries

Copy this directory to Home Assistant's `/config/custom_components/tuya_shutter_retry`,
add `tuya_shutter_retry:` to the live `/config/configuration.yaml`, check the
configuration, and restart Home Assistant. The repository's configuration template
does not enable the integration automatically.

The `tuya_shutter_retry.command` action accepts one `entity_id` and a `direction`
of `open` or `close`. It starts the command independently, retrying Tuya's
`command_rejected` error every 30 seconds for up to 10 minutes. Other failures and
missing or unavailable entities produce a persistent Home Assistant notification.
Repeated refusals produce a notification at the deadline. A new retry command or
an opposite, stop, toggle, or position command for the same cover cancels the
pending attempts.

Acceptance means only that Home Assistant did not report an error; Tuya's SDK can
also suppress duplicate requests or fail to propagate HTTP errors, and these covers
do not report their physical position. Pending retries are lost on Home Assistant
restart. This integration does not retry failures other than Tuya rejections.

Run the isolated tests from the parent `custom_components` directory using the
Python environment in the Home Assistant container:

```sh
python test_tuya_shutter_retry.py
```
