"""The nav link a UI feature app can declare in its ``urls.py`` (see ``heatshield_ui/features.py``)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NavLink:
    """One link in the top navigation bar.

    Attributes:
        label: The link text, for example ``"Cooling centres"``.
        url_name: The URL name to reverse, for example ``"centres:list"``.
        staff_only: Show the link to staff only. This only hides the link; views must still check.
    """

    label: str
    url_name: str
    staff_only: bool = False
