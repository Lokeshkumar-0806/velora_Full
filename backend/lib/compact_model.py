"""Prepare the bundled fully convolutional Silueta network for smaller workers."""
import sys
import onnx
from onnx import numpy_helper


def prepare(source, target):
    model = onnx.load(source)
    graph = model.graph
    # Preserve the 32-pixel encoder stride and scale only spatial axes.
    for value in [*graph.input, *graph.output]:
        for axis in value.type.tensor_type.shape.dim[2:]:
            assert axis.dim_value == 320
            axis.dim_value = 224
    del graph.value_info[:]
    sizes = {node.input[3] for node in graph.node if node.op_type == "Resize"}
    for tensor in graph.initializer:
        if tensor.name in sizes:
            shape = numpy_helper.to_array(tensor).copy()
            shape[2:] = shape[2:] * 224 // 320
            tensor.CopyFrom(numpy_helper.from_array(shape, tensor.name))
            sizes.remove(tensor.name)
    if sizes:
        raise ValueError("Unexpected model resize nodes")
    onnx.save(model, target)


if __name__ == "__main__":
    prepare(*sys.argv[1:])
