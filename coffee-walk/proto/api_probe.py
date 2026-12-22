import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1)
ob = bpy.context.object
m = ob.modifiers.new("Fluid", "FLUID"); m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "LIQUID"
props = sorted(p.identifier for p in d.bl_rna.properties)
print("DOMAIN PROPS:", " ".join(props))
for name in ("cache_type", "cache_data_format", "cache_mesh_format", "simulation_method", "sndparticle_combined_export"):
    try:
        p = d.bl_rna.properties[name]
        print(name, "=", getattr(d, name), "enum:", [e.identifier for e in p.enum_items])
    except Exception as e: print(name, "ERR", e)
for name in ("particle_number","particle_minimum","particle_maximum","particle_band_width","particle_radius","particle_randomness","flip_ratio","resolution_max","time_scale","cfl_condition","timesteps_max","timesteps_min","use_adaptive_timesteps","use_fractions","fractions_threshold","fractions_distance","use_flip_particles","gravity","sys_particle_maximum"):
    try:
        p = d.bl_rna.properties[name]
        rng = (getattr(p, "hard_min", None), getattr(p, "hard_max", None))
        v = getattr(d, name); v = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
        print(name, "=", v, "range", rng)
    except Exception as e: print(name, "ERR", e)
print("particle systems on domain:", [(ps.name, ps.settings.type) for ps in ob.particle_systems])
print("effector_weights gravity:", d.effector_weights.gravity)
try:
    import openvdb; print("openvdb module OK", getattr(openvdb, "__version__", "?"))
except Exception as e: print("no openvdb:", e)
try:
    import pyopenvdb; print("pyopenvdb module OK")
except Exception as e: print("no pyopenvdb:", e)
print("scene gravity", tuple(bpy.context.scene.gravity), bpy.context.scene.use_gravity)
print("threads", bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads)
