#!/usr/bin/env python
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


def main() -> None:
    eastern = ZoneInfo("America/New_York")
    now_et = datetime.now(eastern)

    close_et = datetime.combine(now_et.date(), time(16, 0), tzinfo=eastern)
    if now_et >= close_et:
        close_et += timedelta(days=1)

    total_minutes = int((close_et - now_et).total_seconds() // 60)
    hours, minutes = divmod(total_minutes, 60)

    formatted_time = f"{hours}h {minutes}m"
    print(f"US Markets close in {formatted_time}")


if __name__ == "__main__":
    main()
