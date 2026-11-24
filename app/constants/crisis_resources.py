# Crisis resources shown to the model per country (ISO 3166-1 alpha-2). The model may quote ONLY
# these, exactly as written, and never invents a number. Verified on 2026-11-24 from the web:
# - ERAN 1201: free, 24/7/365 (en.eran.org.il, read in full). The Hebrew service is the main one.
# - 100 police, 101 Magen David Adom, 102 fire: consistent across many sources; gov.il refused the
#   fetch (403), so no official Israeli page was read. Re-check before launch.
# - 988 (call or text) and 911: consistent across many US sources; samhsa.gov refused the fetch
#   (403), so the official page was not read. Re-check before launch.
# - 112: "available worldwide on GSM mobile networks" and used outside the EU in "some
#   countries" (European Commission page, read in full); not guaranteed everywhere.
# - findahelpline.com: run by ThroughLine, free, partners with helplines in 175+ countries.
# The product owner still signs off on every entry before launch.
CRISIS_RESOURCES = {
    'US': (
        '988 Suicide and Crisis Lifeline: call or text 988, free, 24/7. Emergency services: 911.'
    ),
    'IL': (
        'ERAN emotional first aid: call 1201, free, 24/7, Hebrew. '
        'Emergency: 101 (Magen David Adom), 100 (Police).'
    ),
}

# Used when the country is unknown (null) or has no entry above (Bar's rule, 2026-11-24: no match
# means global resources, never "no numbers"). A directory plus the local emergency number, because
# one phone number cannot be right for every country.
GLOBAL_CRISIS_RESOURCES = (
    'Find a Helpline, findahelpline.com, lists free crisis lines by country. '
    'In an emergency call your local emergency number; 112 reaches emergency services on mobile '
    'phones in many countries.'
)
