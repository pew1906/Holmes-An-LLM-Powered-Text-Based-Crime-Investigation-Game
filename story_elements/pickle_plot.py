import os
import pickle


def save_plot(plot, save_path):
    """
    Saves the plot object into plot.pkl inside save_path
    """

    # Ensure directory exists
    os.makedirs(save_path, exist_ok=True)

    file_path = os.path.join(save_path, "plot.pkl")

    with open(file_path, "wb") as f:
        pickle.dump(plot, f)

    print(f"📄 plot.pkl saved at: {file_path}")


def load_plot(save_path):
    """
    Loads plot.pkl from save_path
    """

    file_path = os.path.join(save_path, "plot.pkl")

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Missing file: {file_path}")

    with open(file_path, "rb") as f:
        plot = pickle.load(f)

    print(f"📂 plot.pkl loaded from: {file_path}")

    return plot