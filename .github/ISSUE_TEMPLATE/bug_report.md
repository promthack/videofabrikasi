name: Bug report
description: Video generation fails or output looks wrong
labels: [bug]
body:
  - type: textarea
    id: what-happened
    attributes:
      label: What happened?
      description: Which step failed or looked wrong — plan, rendering, voice, subtitles, or the final MP4?
    validations:
      required: true
  - type: input
    id: topic
    attributes:
      label: Topic used
      placeholder: e.g. hızlı kilo vermenin yolları
    validations:
      required: true
  - type: input
    id: python-version
    attributes:
      label: Python version
    validations:
      required: true
  - type: input
    id: os
    attributes:
      label: Operating system
      placeholder: e.g. Windows 11
    validations:
      required: true
  - type: dropdown
    id: api-key
    attributes:
      label: Was NVIDIA_API_KEY set?
      options:
        - "Yes"
        - "No (local template fallback)"
    validations:
      required: true
  - type: textarea
    id: logs
    attributes:
      label: Log output
      description: Paste the console/log output. Check ciktilar/bilgi.json too.
      render: shell
