import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("../data/rides.csv")

print("Original rows and columns:", df.shape)

df = df.drop_duplicates()
df = df.dropna(subset=["price"])

df["datetime"] = pd.to_datetime(df["time_stamp"], unit="ms")
df["hour"] = df["datetime"].dt.hour
df["day"] = df["datetime"].dt.day_name()
df["month"] = df["datetime"].dt.month
df["is_surge"] = df["surge_multiplier"] > 1

print("Cleaned rows and columns:", df.shape)

df.to_csv("../outputs/cleaned_rides.csv", index=False)
print("Cleaned file saved to outputs/cleaned_rides.csv")

hourly_surge = df.groupby("hour")["surge_multiplier"].mean()

plt.figure(figsize=(10, 5))
hourly_surge.plot(kind="bar")
plt.title("Average Surge Multiplier by Hour")
plt.xlabel("Hour of Day")
plt.ylabel("Average Surge Multiplier")
plt.tight_layout()
plt.savefig("../outputs/surge_by_hour.png")
plt.close()

print("Chart saved to outputs/surge_by_hour.png")

day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
day_surge = df.groupby("day")["surge_multiplier"].mean().reindex(day_order)

plt.figure(figsize=(10, 5))
day_surge.plot(kind="bar")
plt.title("Average Surge Multiplier by Day")
plt.xlabel("Day")
plt.ylabel("Average Surge Multiplier")
plt.tight_layout()
plt.savefig("../outputs/surge_by_day.png")
plt.close()

print("Chart saved to outputs/surge_by_day.png")
source_surge = df.groupby("source")["surge_multiplier"].mean().sort_values(ascending=False)

plt.figure(figsize=(12, 6))
source_surge.head(10).plot(kind="bar")
plt.title("Top 10 Pickup Locations by Average Surge")
plt.xlabel("Pickup Location")
plt.ylabel("Average Surge Multiplier")
plt.tight_layout()
plt.savefig("../outputs/top_pickup_locations_by_surge.png")
plt.close()

print("Chart saved to outputs/top_pickup_locations_by_surge.png")
avg_price_by_hour = df.groupby("hour")["price"].mean()

plt.figure(figsize=(10, 5))
avg_price_by_hour.plot(kind="line", marker="o")
plt.title("Average Fare by Hour")
plt.xlabel("Hour of Day")
plt.ylabel("Average Fare")
plt.tight_layout()
plt.savefig("../outputs/average_fare_by_hour.png")
plt.close()

print("Chart saved to outputs/average_fare_by_hour.png")
cab_price = df.groupby("cab_type")["price"].mean()

plt.figure(figsize=(8, 5))
cab_price.plot(kind="bar")
plt.title("Average Fare by Cab Type")
plt.xlabel("Cab Type")
plt.ylabel("Average Fare")
plt.tight_layout()
plt.savefig("../outputs/average_fare_by_cab_type.png")
plt.close()

print("Chart saved to outputs/average_fare_by_cab_type.png")

cab_surge = df.groupby("cab_type")["surge_multiplier"].mean()

plt.figure(figsize=(8, 5))
cab_surge.plot(kind="bar")
plt.title("Average Surge by Cab Type")
plt.xlabel("Cab Type")
plt.ylabel("Average Surge Multiplier")
plt.tight_layout()
plt.savefig("../outputs/average_surge_by_cab_type.png")
plt.close()

print("Chart saved to outputs/average_surge_by_cab_type.png")
total_rides = len(df)
average_price = df["price"].mean()
average_surge = df["surge_multiplier"].mean()
surge_rides = df["is_surge"].sum()
surge_percent = (surge_rides / total_rides) * 100

top_hour = df.groupby("hour")["surge_multiplier"].mean().idxmax()
top_day = df.groupby("day")["surge_multiplier"].mean().idxmax()
top_source = df.groupby("source")["surge_multiplier"].mean().idxmax()

summary = f"""
Ride Fare Surge Analysis Summary

Total rides analyzed: {total_rides}
Average fare: {average_price:.2f}
Average surge multiplier: {average_surge:.2f}
Surge rides: {surge_rides}
Surge percentage: {surge_percent:.2f}%

Highest average surge hour: {top_hour}
Highest average surge day: {top_day}
Highest average surge pickup location: {top_source}
"""

with open("../outputs/summary_insights.txt", "w") as file:
    file.write(summary)

print("Summary saved to outputs/summary_insights.txt")