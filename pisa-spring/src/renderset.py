"""Shared render settings."""
import bpy


def setup(sc, size, spp, engine='CYCLES'):
    sc.render.engine = engine
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    if engine == 'CYCLES':
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'METAL'; p.refresh_devices()
        for d in p.devices:
            d.use = d.type == 'METAL'
        c = sc.cycles
        c.device = 'GPU'
        c.samples, c.seed, c.use_animated_seed = spp, 7, False
        c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = True, .02, 16
        c.use_denoising, c.denoiser, c.denoising_use_gpu = True, 'OPENIMAGEDENOISE', True
        c.denoising_prefilter, c.denoising_input_passes = 'ACCURATE', 'RGB_ALBEDO_NORMAL'
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 5, 3, 2, 2, 32         # up to 15 dust cards overlap (frame 187)
        c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 6, False, False
        sc.render.use_persistent_data = True
    else:
        sc.eevee.taa_render_samples = spp
