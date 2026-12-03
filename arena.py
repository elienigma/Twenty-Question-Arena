"""Run the Arena directly from a source checkout."""
from twenty import api, localweb

if __name__ == "__main__":
    localweb.run(api.app, 8401)
