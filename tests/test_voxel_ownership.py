"""Each voxel view's CUDA render error lives on its own state object."""
from types import SimpleNamespace


def test_cuda_errors_belong_to_each_view_and_clear_on_recovery(monkeypatch):
    from meltygui.model import cuda_buffer_model
    from meltygui.core.graphics import tensor_core
    from meltygui.core.graphics import cuda_march_core as cuda_march

    class Resources:
        error = None

        def get(self, key, create, *args, **kwargs):
            if self.error:
                raise RuntimeError(self.error)
            return create()

    resources = Resources()
    first, second = SimpleNamespace(cuda_error=None), SimpleNamespace(cuda_error=None)
    volume = SimpleNamespace(view=SimpleNamespace(device='cuda:0'), shape=(2, 3, 4),
                             nf=None, norm=None, _vol_key=1)
    texture = SimpleNamespace(cuda=lambda device: object())
    camera = dict(threshold=0.3, density=0.7, brightness=1.0, contrast=1.0,
                  centered=False, volume_scale=(1.0, 1.0, 1.0))
    image = object()
    # Error ownership is independent of an installed CUDA driver or hardware.
    monkeypatch.setattr(cuda_buffer_model, 'empty_image_buffer', lambda *args: object())
    monkeypatch.setattr(cuda_buffer_model, 'parameter_buffer', lambda *args: object())
    monkeypatch.setattr(tensor_core.traceback, 'print_exc', lambda: None)
    monkeypatch.setattr(tensor_core, '_upload_cuda_image', lambda *args: image)
    monkeypatch.setattr(cuda_march, 'build_mip', lambda *args, **kwargs: object())
    monkeypatch.setattr(cuda_march, 'march', lambda *args, **kwargs: None)

    def render(state):
        return tensor_core._cuda_render(resources, volume, 8, 8, state,
            lut_texture=texture, shade=[0.0] * 16, **camera)

    resources.error = 'first volume failed'
    assert render(first) is None
    assert first.cuda_error == 'cuda_march failed: first volume failed'
    assert second.cuda_error is None
    resources.error = None
    assert render(second) is image
    assert first.cuda_error == 'cuda_march failed: first volume failed'
    assert render(first) is image
    assert first.cuda_error is None
