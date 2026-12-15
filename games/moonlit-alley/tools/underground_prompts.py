"""구구단 세계 · 땅굴 마을 장면 프롬프트. 배경 B=7, 캐릭터 세트 C=5."""
from scene_prompts import P, S
TIME = "warm cozy underground glow from lanterns and glowing mushrooms, soft golden and teal light, friendly and safe atmosphere for children"
PLACE = [
 "A cozy underground tunnel entrance beneath the roots of a giant old tree, smooth earthen walls with curling tree roots, rows of small glowing golden and blue mushrooms lighting the tunnel like little lamps",
 "A busy underground ant storeroom with round earthen chambers connected by tunnels, neat piles of seeds and grains on little wooden shelves, tiny lanterns",
 "A little underground railway station in a burrow, a tiny wooden mine-cart train with several small carts on little tracks, glowing crystals in the rock walls",
 "An underground root garden cave with neat rows of orange carrots growing in soft soil, small holes in the ceiling letting golden sunbeams in, tiny watering cans",
 "A round underground playground cave with smooth earthen slides and grooves, colorful shiny glass marbles rolling along the grooves, glowing mushrooms",
 "An underground concert cave with a little stage made of a big mushroom cap, glowing fireflies floating like stage lights, tiny musical instruments made of leaves and acorns",
 "A grand underground crystal cavern with a big round wooden door carved with patterns, huge sparkling purple and blue crystals growing from the rock walls",
]
CH = [
 "in the middle a cute little brown mole explorer wearing a tiny yellow miner helmet with a glowing headlamp, round pink nose, holding a small glowing mushroom lantern, waving at the viewer",
 "in the center three cute little red ant workers standing upright wearing tiny blue overalls, each carrying a big round seed on its back, cheerful, looking at the viewer",
 "in the center a cute round gray pill bug train conductor wearing a tiny red conductor cap, standing next to the little train whose carts are full of red raspberries, looking at the viewer",
 "in the center a cute smiling pink earthworm gardener wearing a little straw hat and a green leaf scarf, holding a tiny watering can beside rows of carrots, looking at the viewer",
 "in the center a cute shiny green and gold beetle with big friendly round eyes pushing a giant colorful glass marble, looking at the viewer",
 "in the center a cute little green cricket musician with a tiny red bow tie playing a small violin on the mushroom stage, musical notes floating in the air, looking at the viewer",
 "in front of the door in the center sits a large gentle pangolin guardian with golden scales and a small crown, holding a glowing crystal key, calm and wise, looking at the viewer",
]
END = "A cozy burrow exit opening onto a sunny flower meadow at dawn, a cute little brown mole with a yellow miner helmet and a small white fox with a red scarf sitting at the exit waving goodbye, a cozy small house with a red roof in the distance"
BIG = ", the character is large and prominent in the foreground, a close medium shot, taking up about a third of the picture, clearly visible face"
def prompt(i):
    if i == 7: return P + END + ". Warm, hopeful, nostalgic mood, cinematic wide shot, no text"
    return P + PLACE[i] + ", " + TIME + ", " + CH[i] + BIG + ", only animal and insect characters, no humans, no people" + S
