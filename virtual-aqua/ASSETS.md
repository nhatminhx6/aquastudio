# Assets and licensing

Fish use public/fish.png, original AI-generated artwork mapped onto custom cross-section meshes and translucent fin membranes. Rock, sand and individual leaves use procedural geometry. The rear planted banks and driftwood use public/valley.png, original AI-generated artwork created for AquaStudio and mapped onto a contoured mesh. The illustrated branches have limited parallax at oblique angles. No downloaded artwork or remote requests. The offline HTML includes dependency notices.

- [Three.js](https://github.com/mrdoob/three.js), MIT. OrbitControls, RoomEnvironment and PMREM. The procedural room replaces a photographic HDRI.
- [Lucide](https://lucide.dev), ISC and MIT. Toolbar icons.
- React, React DOM, scheduler, use-sync-external-store and Zustand, MIT.

Three Water and WaterRefractionShader were considered. The thin transparent surface uses physical material with displaced vertices to avoid another scene pass. No true glass refraction or screen-space AO yet. Steering is CPU based for 28 agents.

Replace procedural fish with licensed rigged species GLBs, add scanned slate and wood with roughness and normal maps, aquatic plant atlases and a studio HDRI. Record each source URL, creator and commercial redistribution terms before committing.

public/plants.png is an original AI-generated four-quadrant transparent atlas for AquaStudio. It depicts Anubias, Rotala, Monte Carlo and Cryptocoryne. src/foliage.ts maps each cluster to one curved surface per root with independent sway. These have limited depth at extreme angles. Procedural individual blades remain between clusters.
