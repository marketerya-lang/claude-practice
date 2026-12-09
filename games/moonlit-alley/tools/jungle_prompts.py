"""정글 테마 장면 프롬프트 (보통 20까지 ~ 달인). 배경 B=4 한낮 / 5 노을 / 6 밤, 캐릭터 세트 C=3 / 4."""
from scene_prompts import P, S
TIME = {
 4: "on a bright sunny morning, golden sunbeams falling through the jungle canopy, fresh green colors",
 5: "at golden sunset, warm orange and pink light glowing through the jungle, long soft shadows",
 6: "on a magical blue night, soft moonlight, many glowing fireflies floating in the air",
}
PLACE = [
 "A narrow mossy dirt path through a lush tropical jungle, giant monstera and banana leaves, hanging vines and ferns, small glowing round golden fruits hanging from the vines along the path",
 "An old wooden rope suspension bridge hanging between huge jungle trees over a green ravine, banana trees with bunches of yellow bananas, hanging vines",
 "A wide calm jungle river with pink lotus flowers and big lily pads, mangrove roots and tall palm trees on the banks",
 "A small jungle fruit market under a giant banyan tree, wooden stalls with colorful cloth awnings and round paper lanterns, baskets full of ripe yellow mangoes and tropical fruits",
 "A jungle clearing in a gentle tropical rain shower, big colorful spotted mushrooms on the mossy ground, wet giant leaves, small puddles reflecting light",
 "A tall waterfall cliff high above the jungle canopy, mist and rainbows over the treetops, a sky full of twinkling stars and soft clouds",
 "An ancient mossy stone temple gate deep in the jungle covered in vines and flowers, colorful glowing gems set into the carved stone, worn stone steps leading up",
]
CH = {
 3: ["in the middle of the path a cute colorful toucan bird with a big orange beak perches on a low vine, holding a small glowing golden fruit, looking at the viewer",
     "in the center of the bridge stand two cute little monkey twins in tiny red vests, each hugging a bunch of yellow bananas, looking at the viewer",
     "in the center a small wooden rowboat steered by a friendly green crocodile boatman standing upright on two legs, wearing a straw hat and a blue sash, holding an oar, gentle kind smile, cute round animal character, looking at the viewer",
     "in the center a fruit stall where a kind gray elephant lady with a flower headscarf and a white apron sells piles of ripe yellow mangoes, looking at the viewer",
     "in the center three cute small green tree frogs with big round eyes sit under big red spotted mushrooms like umbrellas, raindrops falling, looking at the viewer",
     "in the center a beautiful peacock spirit with glowing blue and green tail feathers spread wide, sparkling golden stars floating up from its feathers into the sky",
     "in front of the gate in the center sits a large gentle tiger guardian spirit wearing a golden necklace with colorful gems, calm and wise, looking at the viewer"],
 4: ["in the middle of the path a small cute green chameleon with a curly tail sits on a vine branch, holding a tiny glowing golden fruit, big round eyes, looking at the viewer",
     "in the center of the bridge a kind old brown sloth grandpa with round spectacles hangs from the rope with one arm, holding a bunch of yellow bananas, sleepy gentle smile, looking at the viewer",
     "in the center a small wooden rowboat with a big friendly gray hippo boatman wearing a straw hat and a striped shirt, holding an oar, looking at the viewer",
     "in the center a cozy fruit stall where a friendly orange orangutan shopkeeper with a white headband sells piles of ripe yellow mangoes, looking at the viewer",
     "in the center a cute baby rhinoceros in a small yellow raincoat holds a big green leaf over its head like an umbrella, colorful mushrooms around it, raindrops falling, looking at the viewer",
     "glowing butterfly fairies with shimmering blue wings flutter through the sky in the center, trailing sparkling golden stars",
     "in front of the gate in the center sits a big old wise green crocodile king wearing a small golden crown and a red royal cape, friendly smile, cute round animal character, looking at the viewer"],
}
END = {
 4: "A bright morning at the edge of a lush jungle, palm trees and tropical flowers, a cozy small house with a red roof and warm lit windows at the end of a dirt path, a small white fox with a red scarf sitting by the path waving goodbye",
 5: "A golden sunset at the edge of a tropical jungle by the sea, palm trees, a cozy small house with a red roof and warm lit windows at the end of a sandy path, a small white fox with a red scarf sitting by the path waving goodbye",
 6: "A peaceful moonlit night at the edge of a jungle, fireflies over a meadow, a cozy small house with a red roof and warm lit windows at the end of a dirt path, a small white fox with a red scarf sitting by the path waving goodbye",
}
BIG = ", the character is large and prominent in the foreground, a close medium shot, taking up about a third of the picture, clearly visible face"
def prompt(b, c, i):
    if i == 7: return P + END[b] + ". Warm, hopeful, nostalgic mood, cinematic wide shot, no text"
    return P + PLACE[i] + " " + TIME[b] + ", " + CH[c][i] + BIG + ", only animal characters, no humans, no people" + S
