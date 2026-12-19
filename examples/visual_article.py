from pathlib import Path

from pillow_document import DocumentWriter

examples_directory = Path(__file__).resolve().parent
project_directory = examples_directory.parent

writer = DocumentWriter(600, 900, margin=40)

writer.write_line("The Arctic Fox", font_size=40, color="#445c5b", align="center")

writer.image(examples_directory / "assets" / "arctic_fox.jpg", width=400, margin=20)
writer.write(
    "The Arctic fox, also known as the white fox, polar fox, or snow fox, is a small "
    "species of fox native to the Arctic regions of the Northern Hemisphere and common "
    "throughout the Arctic tundra biome. It is well adapted to living in cold environments, "
    "and is best known for its thick, warm fur that is also used as camouflage. It has a "
    "large and very fluffy tail. In the wild, most individuals do not live past their first "
    "year but some exceptional ones survive up to 11 years. (from Wikipedia)",
    font_size=18,
)

# Images go to output/ in the project root, which git ignores.
output_directory = project_directory / "output"
output_directory.mkdir(exist_ok=True)
writer.save(output_directory / "The arctic fox visual article.png")
