"""Небольшой собственный набор линейных SVG-иконок."""
from markupsafe import Markup

PATHS = {
    "paw": '<circle cx="5.5" cy="10" r="1.8"/><circle cx="9" cy="5.8" r="1.9"/><circle cx="15" cy="5.8" r="1.9"/><circle cx="18.5" cy="10" r="1.8"/><path d="M12 11c-3 0-5.800 4.200-5.800 6.600 0 3.200 3.400 1.900 5.800 1.900s5.800 1.300 5.800-1.900C17.800 15.200 15 11 12 11Z"/>',
    "stethoscope": '<path d="M5 3v6a5 5 0 0 0 10 0V3"/><path d="M10 14v2a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="11.500" r="2.200"/>',
    "syringe": '<path d="m17 3 4 4M19 5l-3 3M9 7l8 8M14 6l4 4-8 8H6v-4l8-8ZM6 18l-3 3M10 11l2 2"/>',
    "tooth": '<path d="M7 3C4.500 3 3 5 3.500 8c.4 2.400 1.600 3 2 6 .5 3.500 1 7 2.500 7s1.500-5.500 4-5.500 2.500 5.500 4 5.500 2-3.500 2.500-7c.4-3 1.600-3.600 2-6C21 5 19.500 3 17 3c-2 0-3 1-5 1S9 3 7 3Z"/>',
    "scissors": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.500 7.800 20 18M8.500 16.200 20 6"/>',
    "pulse": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "drop": '<path d="M12 3s6.500 7 6.500 11.500a6.500 6.500 0 0 1-13 0C5.500 10 12 3 12 3Z"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "sparkle": '<path d="M12 3c1 5.500 3.500 8 9 9-5.500 1-8 3.500-9 9-1-5.500-3.500-8-9-9 5.500-1 8-3.500 9-9Z"/>',
    "clipboard": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 10h6M9 14h6M9 18h3"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.500 2"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.500 3.500-6.500 8-6.500s8 2 8 6.500"/>',
    "users": '<circle cx="9" cy="8" r="3.500"/><path d="M2.500 20c0-4 3-6 6.500-6s6.500 2 6.500 6M16 4.800a3.500 3.500 0 0 1 0 6.400M18 14.500c2.200.8 3.500 2.700 3.500 5.500"/>',
    "shield": '<path d="M12 3 4 6v6c0 5 3.500 8 8 9 4.500-1 8-4 8-9V6l-8-3Z"/><path d="m8.500 12 2.500 2.500 4.500-5"/>',
    "heart": '<path d="M12 20S3 14.700 3 8.800C3 6 5 4 7.700 4c1.800 0 3.400 1 4.300 2.500C12.900 5 14.500 4 16.300 4 19 4 21 6 21 8.800 21 14.700 12 20 12 20Z"/>',
    "phone": '<path d="M5 3h4l2 5-2.500 1.500a12 12 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2C10 21 3 14 3 5a2 2 0 0 1 2-2Z"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7 8 6 8-6"/>',
    "pin": '<path d="M12 21s7-6.200 7-11.500a7 7 0 0 0-14 0C5 14.800 12 21 12 21Z"/><circle cx="12" cy="9.500" r="2.500"/>',
    "check": '<path d="m4 12.500 5 5L20 6.500"/>',
    "arrow": '<path d="M4 12h16m-6-6 6 6-6 6"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "chart": '<path d="M4 4v16h16M8 16v-4M12 16V8M16 16v-6"/>',
    "home": '<path d="m3 11 9-8 9 8M5 10v11h14V10M10 21v-6h4v6"/>',
    "logout": '<path d="M10 4H5v16h5M14 8l4 4-4 4M9 12h9"/>',
}


def icon(name, css_class="icon"):
    return Markup(
        f'<svg class="{css_class}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'{PATHS.get(name, PATHS["paw"])}</svg>')
