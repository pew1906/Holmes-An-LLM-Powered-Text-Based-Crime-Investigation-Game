import os
import threading
from model_config import query_text


def simulate_convo(interaction, prompt):
    """
    Simulates a conversation between two suspects using Groq with auto model fallback.

    Parameters:
        interaction (SharedInteraction): The interaction object to store the simulated conversation.
        prompt (str): The prompt to use for generating the conversation.
    """
    try:
        content = query_text(prompt, "Generate this conversation.", max_tokens=500, temperature=0.75)
        if content:
            print(content)
            interaction.set_text(content)
        else:
            print("⚠️ All models failed for conversation generation")
    except Exception as e:
        print("⚠️ Error in simulate_convo:", e)


def generate_convo(interaction, suspect_a, suspect_b, suspect_a_action, suspect_b_action, plot):
    """
    Generates a conversation between two suspects based on provided actions and context.

    Parameters:
        interaction (SharedInteraction): The interaction object to store the generated conversation.
        suspect_a (Suspect): The first suspect involved in the conversation.
        suspect_b (Suspect): The second suspect involved in the conversation.
        suspect_a_action (str): The action of suspect A at the timestamp.
        suspect_b_action (str): The action of suspect B at the timestamp.
        plot (Plot): The plot object containing details of the case.
    """
    prompt = (f"Timestamp: {interaction.time}. Context: A murder has taken place. Details: \n{plot.get_info}. "
              f"Suspect {suspect_a.name} details: \n\n{suspect_a.get_info()}. "
              f"Suspect {suspect_b.name} details: \n\n{suspect_b.get_info()}. "
              f"Simulate a conversation between "
              f"{suspect_a.name} and {suspect_b.name}.\n\n"
              f"This is what the two are doing at the time. Base the convo off of this:\n\n"
              f"{suspect_a_action}\n\n"
              f"{suspect_b_action}\n"
              )

    simulate_convo(interaction, prompt)


def generate_shared_interactions(plot):
    """
    Iterates over all shared interactions in the plot to generate and store conversations.

    Parameters:
        plot (object): The plot object containing details of the case and timeline.
    """
    timeline = plot.timeline
    shared_interactions_timeline = plot.shared_interactions
    name_to_action_dicts = plot.get_suspect_name_to_action()
    name_to_suspect_dict = plot.get_name_to_suspect_dict()

    threads = []

    for i, timestamp in enumerate(timeline):
        interaction = shared_interactions_timeline[i]
        if interaction.interaction_id is not None:
            suspect_a_name = interaction.suspect_a
            suspect_b_name = interaction.suspect_b

            suspect_a = name_to_suspect_dict[suspect_a_name]
            suspect_b = name_to_suspect_dict[suspect_b_name]

            suspect_a_action = name_to_action_dicts[i][suspect_a_name]
            suspect_b_action = name_to_action_dicts[i][suspect_b_name]

            t = threading.Thread(target=generate_convo,
                                 args=(interaction, suspect_a, suspect_b, suspect_a_action, suspect_b_action, plot))
            threads.append(t)
            t.start()

    for t in threads:
        t.join()