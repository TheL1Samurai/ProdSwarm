from pycatia import catia
from pycatia.mec_mod_interfaces.part import Part
from pycatia.mec_mod_interfaces.body import Body
from pycatia.mec_mod_interfaces.hybrid_body import HybridBody
import os

# Initialize CATIA application
caa = catia()

# Create a new part document
documents = caa.documents
part_document = documents.add('Part')

# Get the part
part = part_document.part

# Get the main body
main_body = part.main_body

# Get the shape factory
shape_factory = part.shape_factory

# Define parameters for the composite pipe
outer_diameter = 120  # mm, within the specified range of 100 mm to 150 mm
inner_diameter = outer_diameter - 10 * 2  # mm, considering wall thickness of 10 mm
length = 1000  # mm

# Create a sketch for the pipe profile
hybrid_shape_factory = part.hybrid_shape_factory
xy_plane = part.origin_elements.plane_xy

# Ensure the 'Geometrical Set.1' exists or create it if necessary
hybrid_bodies = part.hybrid_bodies
try:
    geometrical_set = hybrid_bodies.item('Geometrical Set.1')
except Exception:
    geometrical_set = hybrid_bodies.add()
    geometrical_set.name = 'Geometrical Set.1'

sketches = geometrical_set.hybrid_sketches
sketch = sketches.add(xy_plane)

# Open the sketch for editing
factory_2d = sketch.open_edition()

# Create the outer circle
outer_circle = factory_2d.create_circle(0, 0, outer_diameter / 2, 0, 0)

# Create the inner circle
inner_circle = factory_2d.create_circle(0, 0, inner_diameter / 2, 0, 0)

# Close the sketch
sketch.close_edition()

# Create a pad (extrusion) from the sketch
# Ensure the sketch is in the correct body
part.in_work_object = main_body
pad = shape_factory.add_new_pad(sketch, length)

# Update the part to reflect changes
part.update()

# Save the part with an absolute path
# Use os.path to ensure the path is correctly formatted
absolute_path = os.path.join(os.path.expanduser('~'), 'Documents', 'Material_and_Structural_Subsystem.CATPart')
part_document.save_as(absolute_path, overwrite=True)

# Close the document
# part_document.close()