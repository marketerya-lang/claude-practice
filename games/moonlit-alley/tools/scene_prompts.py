"""난이도별 장면 그림 프롬프트 (배경 계절 B × 캐릭터 세트 C)."""
P = "Hand-painted 2D Japanese anime film background art, soft gouache and watercolor texture, lush detailed painterly style. "
S = ". Nostalgic, magical, gentle mood, cinematic wide shot, no text, no letters, no signs"
BG = {
 1: ["A narrow stone path through an autumn maple forest at golden evening, red and orange maple leaves falling, old stone lanterns glowing along the path",
     "An old mossy arched stone bridge over a forest stream on an autumn afternoon, golden ginkgo and red maple trees, fallen leaves floating on the water",
     "A wide calm river at autumn sunset, golden reeds and silver pampas grass on the banks, pink lotus flowers floating, orange sky reflected in the water",
     "A narrow old-town market alley on an autumn festival evening, wooden shops, glowing paper lanterns overhead, persimmons hanging under the eaves, maple leaves on the stone pavement",
     "A quiet back alley in autumn drizzle at evening, wet cobblestones reflecting warm window light, red maple leaves on the stones, old tiled roofs",
     "A grassy hilltop with silver pampas grass on an autumn night, a huge golden harvest moon and a starry sky with the milky way",
     "Long stone steps leading up a hill to a small red shrine gate on an autumn evening, flaming red maple trees on both sides, golden sky, falling leaves"],
 2: ["A narrow stone path through a snowy cedar forest on a quiet winter night, soft falling snow, old stone lanterns glowing warm along the path, blue moonlight",
     "An old arched stone bridge over a half-frozen forest stream on a snowy winter evening, snow on the railings, icicles, pale pink twilight sky",
     "A wide quiet river on a snowy winter night, snow covered banks, glowing lotus flowers and lotus lanterns floating on the dark water, falling snowflakes, deep blue sky",
     "A narrow old-town night market alley in winter, snow on the tiled roofs, steam rising from food stalls, glowing paper lanterns, warm light on the snowy pavement",
     "A quiet back alley on a snowy winter evening, gentle falling snow, warm window light, old tiled roofs covered in snow",
     "A snowy hilltop on a clear winter night, glowing green and violet aurora across a starry sky, snow sparkling under the stars",
     "Long snowy stone steps leading up a hill to a small red shrine gate on a winter night, snow covered pine trees, glowing stone lanterns, falling snow"],
 3: ["A narrow stone path through a misty spring forest in the early morning, fresh green leaves, pink wild azaleas, soft golden sunbeams through the mist, old stone lanterns along the path",
     "An old arched stone bridge over a clear stream on a spring morning, purple wisteria hanging, fresh green ferns, sunlight sparkling on the water",
     "A wide river on a misty spring morning, pink lotus flowers and lily pads, willow trees with fresh green leaves, soft pastel sunrise",
     "A narrow old-town market alley on a spring evening, cherry blossom petals drifting, colorful paper lanterns and carp streamers, warm light",
     "A quiet back alley in soft spring rain, blue and purple hydrangeas blooming along the walls, wet cobblestones reflecting warm light",
     "A flowery hilltop on a warm spring night, fields of small white and yellow flowers, a starry sky with soft pastel clouds",
     "Long stone steps leading up a hill to a small red shrine gate on a spring morning, hanging purple wisteria and fresh green maple trees, soft sunlight"],
}
CH = {
 0: ["in the middle of the path sits a small white fox spirit with a red scarf, holding a glowing paper lantern on a stick, looking at the viewer kindly",
     "on the bridge three tiny cute round acorn spirits with acorn caps and little dot eyes stand together in the center of the image, scattered acorns on the stones",
     "in the center a small wooden rowboat with a friendly brown otter boatman standing upright wearing a straw hat and holding an oar, looking at the viewer",
     "in the center a small food stall with a red awning where a kind old raccoon dog grandmother with a blue headscarf and white apron sells skewers of pink white and green rice dumplings",
     "in the center several cute friendly umbrella spirits, each one is an open traditional oil-paper umbrella in blue, pink or yellow with one big friendly eye and a little tongue on its canopy, hopping on the umbrella's single wooden handle like a leg, playful",
     "a huge gentle white cloud whale swims through the sky in the center, spouting a fountain of sparkling golden stars from its blowhole",
     "at the top of the steps in the center sits a large white calico guardian cat spirit with a red collar and a golden bell, calm and wise, looking at the viewer"],
 1: ["in the middle of the path a round fluffy brown owl spirit with big kind eyes and a tiny knitted hat perches on a stone lantern, holding a glowing paper lantern, looking at the viewer",
     "in the center of the bridge stand two cute little squirrel brothers in tiny green vests, each hugging a big acorn, scattered acorns on the stones, looking at the viewer",
     "in the center a small wooden rowboat with a friendly green frog boatman wearing a straw hat and a blue coat, holding an oar, looking at the viewer",
     "in the center a small dumpling stall with a striped awning where a gentle white rabbit lady with a pink apron and headscarf sells skewers of pink white and green rice dumplings",
     "in the center a chubby friendly toad umbrella seller in a wide straw hat carries a big bundle of colorful paper umbrellas on his back, several open paper umbrellas beside him",
     "on the hill in the center stands a large gentle white spirit deer with glowing branch-like antlers, from which sparkling golden stars float up into the sky",
     "at the top of the steps in the center stands a tall elegant white crane spirit in a red and white shrine robe, holding a staff hung with golden bells, looking at the viewer"],
 2: ["above the middle of the path floats a tiny cute glowing firefly sprite girl with leaf wings, holding a small paper lantern, many fireflies around her, looking at the viewer",
     "in the center of the bridge stands a kind old hedgehog grandpa with round spectacles and a walking stick, carrying a woven basket full of acorns, looking at the viewer",
     "in the center a small wooden boat with a tall graceful grey heron bird with long legs, a long beak and grey feathers, wearing a small straw hat and steering with a long bamboo pole, an animal bird character not a human, looking at the viewer",
     "in the center a cozy dumpling stall where a big friendly brown bear shopkeeper with a white headband grills skewers of pink white and green rice dumplings",
     "in the center a cute anthropomorphic old tortoise animal with a big green patterned shell on his back, a white beard and tiny round glasses, standing on two legs and holding a big red paper umbrella, several small colorful paper umbrellas leaning beside him, an animal character not a human",
     "giant translucent glowing sky jellyfish spirits float through the sky in the center, their long tentacles trailing sparkling golden stars",
     "at the top of the steps in the center sits a small cute white baby dragon spirit with a soft fluffy mane and tiny horns, wearing a red cord with golden bells, looking at the viewer"],
}
END = {
 1: "Sunrise over golden autumn rice fields and rolling hills, a cozy small house with a red roof and warm lit windows at the end of a dirt path, red maple trees, soft pink clouds, a small white fox with a red scarf sitting by the path waving goodbye",
 2: "A snowy winter morning over white rolling countryside hills, a cozy small house with a red roof, warm lit windows and smoke from the chimney at the end of a snowy path, soft pink sunrise, a small white fox with a red scarf sitting by the path waving goodbye",
 3: "A spring morning over green rolling countryside hills full of wildflowers and cherry blossom trees, a cozy small house with a red roof and warm lit windows at the end of a dirt path, a small white fox with a red scarf sitting by the path waving goodbye",
}
def prompt(b, c, i):
    if i == 7: return P + END[b] + ". Warm, hopeful, nostalgic mood, cinematic wide shot, no text"
    return P + BG[b][i] + ", " + CH[c][i] + S
if __name__ == "__main__":
    import json, sys
    b, c, i = map(int, sys.argv[1:4]); print(prompt(b, c, i))
