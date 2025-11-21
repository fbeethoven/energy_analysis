import matplotlib.pyplot as plt


plt.style.use("seaborn")
plt.rcParams['figure.facecolor'] = (.95, .95, .95, 1)
plt.figure(figsize=(12, 5))


INDDEM, INDGEN, IMBALNGC, MELNGC

# https://data.elexon.co.uk/bmrs/api/v1/forecast/indicated/day-ahead/evolution?settlementDate=2025-11-20&settlementPeriod=1&format=csv
def get_data():
    # https://bmrs.elexon.co.uk/api-documentation/endpoint/forecast/indicated/day-ahead/evolution
    # https://data.elexon.co.uk/bmrs/api/v1/forecast/indicated/day-ahead/evolution?settlementDate=2025-11-20&settlementPeriod=1&format=csv
    # https://bmrs.elexon.co.uk/api-documentation/endpoint/forecast/generation/wind-and-solar/day-ahead
    # https://bmrs.elexon.co.uk/api-documentation/endpoint/generation/actual/per-type/wind-and-solar


def plot_graph():
    # plot graph for quantity and recommendation
    x = list(range(2, 20))

    plt.plot(x, quantity, label="bin_acc_025")
    plt.plot(x, recommendation, label="top_5_acc")

    plt.title("Recommendation vs Quantity", fontsize=16, fontweight="bold")
    plt.xlabel("Number of Bins", fontsize=14)
    plt.ylabel("Error metric", fontsize=14)
    plt.legend(fontsize=14)
    plt.show()



    plt.subplot(221)
    plt.hist(df.length, 20, rwidth=0.95)
    plt.title(f"Min Support {support} (without Salt and Pepper)", fontweight="bold")
    plt.suptitle("Length of Itemsets", fontsize=16, fontweight="bold")
    plt.show()


def main():
    print("Hello from energy-analysis!")


if __name__ == "__main__":
    main()
