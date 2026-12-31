"""Where modules built on accounts add to its pages, because accounts may not import them."""

# Form classes shown on the page for a new user, registered in AppConfig.ready(). Each one has:
#   __init__(data, *, actor), page_template, is_useful(), and save(actor, user), called after the user is created.
new_user_sections = []
