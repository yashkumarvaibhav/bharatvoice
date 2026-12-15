"""Linked rows whose exceptions, rates and applicability must stay together."""

# A single option may depend on several rows. All must survive packing and pin checks.
SUPPORT = {
    "casa-p5": ("casa-p37",),
    "casa-p4": ("casa-p36",),
    "casa-p195": ("casa-p196",),
    "casa-p961": ("casa-p962", "casa-p963", "casa-p964"),
    "casa-p431": ("casa-p430", "casa-p432"),
    "casa-p649": ("casa-p648",),
    "casa-p309": ("casa-p310", "casa-p311", "casa-p312"),
    "casa-p315": ("casa-p314", "casa-p316", "casa-p317"),
    **{f"rates-6-0-{i}": ("rates-6-0-11",) for i in (3, 4, 5, 7, 9, 10)},
    "mf-p11": ("mf-p12",),
}
