from flask_mail import Mail as email
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

mail = email()
limiter = Limiter(key_func=get_remote_address)