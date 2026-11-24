from app.application import create_application
from app.config.settings import get_settings

app = create_application(get_settings())
