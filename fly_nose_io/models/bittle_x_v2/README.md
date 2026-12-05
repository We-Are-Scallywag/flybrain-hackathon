# Bittle X V2 visual proxy

![Three-quarter view of the black and yellow Bittle X V2 visual proxy](preview.png)

The [editable SolidCraft model](bittle_x_v2_proxy.sc) depicts the arm-free robot in a neutral standing pose. The [STEP assembly](bittle_x_v2_proxy.step) carries the geometry into other CAD tools. This is an independently drawn approximation based on Petoi's [black-and-yellow product photograph](https://www.petoi.com/cdn/shop/files/BittleBlackYellowcleanbg_493x.jpg?v=1782525667) and [pose photographs](https://www.petoi.com/cdn/shop/files/BittleX9bittle_3x2Large_7e144420-9bf4-4c23-818a-3d8f41fdb223_493x.jpg?v=1782525666) from the [Bittle X product page](https://www.petoi.com/products/petoi-robot-dog-bittle-x-voice-controlled).

## Dimensions and placement

The model uses millimetres. The snout points along +X, the width spans Y, and the feet touch Z = 0. Its bounding box runs from (−100, −45.7, 0) to (90, 45.7, 107) mm. Scale millimetres by 0.001 for a metre-based scene.

Petoi's linked [specification table](https://www.petoi.com/pages/bittle-x-robot-dog-with-arm-specifications) lists 190 × 153 × 107 mm. The table gives no dimensioned drawing or pose, and its URL mentions the arm. We used 190 mm as a nose-to-tail length anchor and 107 mm as a floor-to-ear height anchor. We estimated the standing width from the photos. The model spans 91.4 mm across the legs, so users needing clearance should retain the manufacturer's 153 mm figure as a separate reference until the pose and dimensions can be checked.

The photos informed the shapes and placement of the back cover, belly, head and jaw, ears, upturned tail, exposed joint caps, bent shins and round feet. Link lengths, joint centres, stance, cross-sections and material colours are visual estimates. The assembly is suitable for scene placement and illustration. Internal electronics, joint constraints, contact surfaces for gait simulation, mass distribution and fabrication tolerances would require independent measurements.

## Verification

SolidCraft CLI 0.55.0 evaluated the saved native file and reimported the STEP file. Each reported 43 closed bodies, zero open bodies and 190 faces. Both gave the same bounding box to 0.01 mm. The native document has 74 timeline entries. To repeat the geometry checks from this directory, run:

```sh
solidcraft-cli eval bittle_x_v2_proxy.sc
solidcraft-cli eval bittle_x_v2_proxy.step
```
