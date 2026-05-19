from story_elements.plot import Plot
from story_elements.victim import Victim
from story_elements.suspect import Suspect
from story_elements.murder_details import MurderDetails


def parse_story(data):
    if data is None:
        raise ValueError("Story data is None")

    # ---------------- PLOT DETAILS ---------------- #
    plot_data = data.get("plot_details", {})

    # ---------------- VICTIM ---------------- #
    victim_data = plot_data.get("victim", {})
    victim = Victim(
        victim_data.get("name", "Unknown Victim"),
        victim_data.get("bio", "No bio available")
    )

    # ---------------- MURDER DETAILS ---------------- #
    murder_data = plot_data.get("murder_details", {})
    murder_details = MurderDetails(
        murder_description=murder_data.get("murder_description", "Unknown cause of death"),
        murder_setting=murder_data.get("murder_setting", "Unknown setting"),
        murder_weapon=murder_data.get("murder_weapon", "Unknown weapon"),
        murder_action=murder_data.get("murder_action", "Unknown action")
    )

    # ---------------- SUSPECTS ---------------- #
    suspects = []
    for i in range(1, 5):
        s = data.get(f"suspect_{i}", {})
        tags = [s.get(f"tag_{j}", "") for j in range(1, 6)]
        suspect = Suspect(
            name=s.get("name", f"Suspect {i}"),
            bio=s.get("bio", "No bio"),
            tags=tags,
            victim_connection=s.get("victim_connection", "unknown"),
            guilty=s.get("guilty", False),
            id=i
        )
        suspects.append(suspect)

    # ---------------- PLOT ---------------- #
    plot = Plot(
        summary=plot_data.get("summary", "No summary available."),
        victim=victim,
        murder_details=murder_details,
        suspects=suspects
    )

    return plot, suspects