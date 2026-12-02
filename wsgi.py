"""Production entry point; database belongs on a persistent volume."""
from advising.app import Application

application = Application()
