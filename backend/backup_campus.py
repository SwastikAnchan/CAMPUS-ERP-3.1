"""Back up the configured database without changing the schema."""
from migrate_exams import backup

if __name__ == "__main__":
    backup()
