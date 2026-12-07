from datetime import datetime

from time_budget import calculate_available_hours

periods = [
    {
        "start": datetime(2026, 12, 7, 8, 0),
        "end": datetime(2026, 12, 8, 8, 0)
    }
]

# Lịch bận mẫu giống nhau mỗi ngày
weekly_busy = {
    day: [
        ("11:00", "19:00"),
        ("21:00", "08:00")
    ]
    for day in range(7)
}

# Lịch bận phát sinh
fixed_busy = [
    ("07/12/2026 09:00", "07/12/2026 10:00")
]

result = calculate_available_hours(
    periods,
    weekly_busy,
    fixed_busy
)

print("Available hours:", result["available_hours"])

print("\nFree intervals:")

for t, intervals in result["free_intervals"].items():

    for start, end in intervals:

        print(start, "->", end)

# Kiểm thử tự động
assert result["available_hours"] == [4.0]

print("\nTest passed")