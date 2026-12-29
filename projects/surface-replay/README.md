# Surface Replay

[Open the interactive demo](https://kashifsmerchant.github.io/kashifsmerchant/projects/surface-replay/)

A camera turn can make a still face look as if it moved. Rotate a generic 3D mesh, compare raw and aligned motion, then remove part of the surface and see when the comparison stops.

Open **index.html** in a browser. Select **Camera turn**, switch between **Raw** and **Aligned**, and drag the motion slider. **Play all four** also shows a smile, a brow raise and a partial view. Drag the mesh or use the arrow keys to rotate it.

## Design

The 468 reference vertices have known correspondences. Two smooth procedural deformations simulate facial movement. The camera adds up to 0.34 radians of yaw. Its exact inverse removes that component before computing the root mean square of the per-vertex Euclidean distances as a percentage of the reference outer eye span. The heat map represents residual distance. Three horizontal bands summarize where it occurred.

The partial-view test masks part of one side. Below 90% coverage the viewer suppresses the scores. This illustrative threshold makes abstention observable. The known camera angle makes this a controlled geometry experiment. There is no inference from real photos, no camera access and no upload.

Run the geometry checks with `node --test geometry.test.cjs`. See [NOTICE](NOTICE) for the original MediaPipe geometry and its license.
