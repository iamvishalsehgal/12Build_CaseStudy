import json
from pathlib import Path

from pypdf import PdfWriter
from reportlab.pdfgen import canvas


_EXAMPLES = {
    "quote": (
        (
            "The proposed works are priced at $18,400 excluding tax. "
            "This offer remains open for 30 days from the date shown.",
            "We can complete the installation for a fixed sum of $7,250. "
            "The price includes labour and standard materials.",
        ),
        (
            "Our estimate for the revised package is $32,100. "
            "Any additional work will be valued separately.",
            "Please find our commercial offer for the site works: "
            "$4,800 for preparation and $9,600 for installation.",
        ),
        (
            "The supplier has allowed $12,750 for the requested package. "
            "Prices are held until 18 October.",
            "We offer to carry out the access improvements for $6,320, "
            "with payment due within 30 days of completion.",
        ),
    ),
    "drawing": (
        (
            "North elevation, proposed entrance canopy. Scale 1:100. "
            "All dimensions are in millimetres; verify on site before work.",
            "Ground floor plan, revision C. Door positions are indicative. "
            "Refer to the schedule for opening sizes.",
        ),
        (
            "Section B-B through the service yard. Finished floor level "
            "is shown relative to the project datum.",
            "Site layout, issue 2. The boundary line and drainage route "
            "are shown for coordination.",
        ),
        (
            "Roof plan with setting-out dimensions. Do not scale this sheet; "
            "report discrepancies before construction.",
            "Typical wall detail at grid 4. Materials and interfaces "
            "are illustrated for the installation team.",
        ),
    ),
    "specification": (
        (
            "Internal partitions shall use galvanized steel framing at "
            "600 mm centres with two layers of fire-rated board.",
            "Apply a low-VOC primer to prepared surfaces, followed by "
            "two uniform coats of durable interior finish.",
        ),
        (
            "External paving shall be laid to falls on a compacted "
            "sub-base. Joints are to be filled with kiln-dried sand.",
            "Provide mineral wool insulation with a declared thermal "
            "conductivity not exceeding 0.035 W/mK.",
        ),
        (
            "Concrete shall achieve the scheduled strength class and be "
            "cured in accordance with the supplier's recommendations.",
            "Install the membrane with sealed laps and turn-ups at all "
            "penetrations, following the product data sheet.",
        ),
    ),
    "bill_of_quantities": (
        (
            "Preliminaries, site establishment: 1 item. Strip foundations: "
            "42 m3. Reinforced ground slab: 185 m2.",
            "Measured work: remove existing surfacing, 240 m2; supply "
            "kerbs, 86 m; install channel drain, 34 m.",
        ),
        (
            "Schedule of quantities: blockwork, 126 m2; cavity insulation, "
            "126 m2; lintels, 14 nr.",
            "Earthworks: excavation 68 m3, disposal 21 m3, imported "
            "granular fill 32 m3, compacted in layers.",
        ),
        (
            "Pricing schedule: suspended ceiling, 310 m2; access panels, "
            "8 nr; perimeter trim, 74 m.",
            "Measured items include 52 m of pipework, 11 valves, and "
            "4 connection points, measured net.",
        ),
    ),
    "contract": (
        (
            "The contractor shall commence on 12 May and achieve practical "
            "completion within 24 weeks. Changes require written agreement.",
            "The parties agree that payment applications are submitted "
            "monthly, with payment made within 21 days of certification.",
        ),
        (
            "The employer appoints the contractor to deliver the works "
            "described in the contract documents for the agreed sum.",
            "Neither party may transfer its rights without prior written "
            "consent. Notices must be sent to the addresses in the schedule.",
        ),
        (
            "The defects period is 12 months from completion. The contractor "
            "will remedy notified defects within a reasonable period.",
            "This agreement takes effect on signature by both parties and "
            "is governed by the laws stated in the particulars.",
        ),
    ),
    "other": (
        (
            "Staff induction record: the new team member completed the "
            "workplace orientation and emergency briefing.",
            "Vehicle inspection log: lights, tyres, mirrors, and warning "
            "equipment checked before the morning journey.",
        ),
        (
            "Community newsletter: the library will host a family reading "
            "event on Saturday from 10:00 until noon.",
            "Information security notice: lock your workstation when "
            "leaving the office and report suspicious messages.",
        ),
        (
            "Expense claim guidance: attach itemised receipts and submit "
            "the form to payroll by the fifth working day.",
            "First aid training attendance: participants reviewed incident "
            "reporting and the location of the nearest kits.",
        ),
    ),
}

_AMBIGUOUS_EXAMPLES_BY_SPLIT = {
    "training": (
        "The quantity schedule appears beside the contract agreement, "
        "which sets the payment terms.",
        "The quote contains a blueprint and technical drawing of the "
        "planned entrance.",
    ),
    "validation": (
        "The quoted price forms one section; the contract agreement and "
        "terms and conditions form another.",
        "The technical drawing includes a material specification and "
        "technical specification for the wall assembly.",
    ),
    "final_test": (
        "The elevation shows the revised entrance. Materials shall meet the "
        "performance schedule, and the fixed price is $15,200.",
        "The proposed layout is shown on the attached plan. The offer is "
        "$12,000, and the contractor shall complete the works within 10 weeks.",
    ),
}

_VALIDATION_AMBIGUOUS_EXAMPLES = (
    (
        "conflicting",
        "The bill of quantities accompanies the signed contract agreement, "
        "including terms and conditions.",
    ),
    (
        "conflicting",
        "The supplier quote contains the annotated site plan and floor plan "
        "that define its priced scope.",
    ),
    (
        "conflicting",
        "A blueprint is attached to the contract agreement, which sets "
        "the project terms and conditions.",
    ),
    (
        "conflicting",
        "The quotation includes the technical specification and material "
        "specification for the delivered components.",
    ),
    (
        "insufficient",
        "The total includes materials, quantities, and party details.",
    ),
    (
        "insufficient",
        "The price and total are listed without any description of the "
        "document's purpose or the work being priced.",
    ),
    (
        "insufficient",
        "A brief fragment reads 'revision C, 12 May, noted for review' "
        "with no title or body text.",
    ),
    (
        "insufficient",
        "The extraction contains only 'section 2' and a page number; "
        "no other words were recovered.",
    ),
    (
        "insufficient",
        "The page mentions work completed last week and asks for a "
        "follow-up, without describing the document's purpose.",
    ),
    (
        "insufficient",
        "A cover fragment lists a project code, issue date, and contact "
        "name, but no title or substantive content.",
    ),
)

_PDF_TEXT = {
    "valid": "Project meeting record. Actions and owners are listed below.",
    "sparse": "Site note",
    "end_to_end": (
        "Project correspondence: confirm the access arrangements "
        "before the scheduled site visit."
    ),
}


def generate_fixtures(output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    classification = []
    sequence = 0
    for split_index, split in enumerate(("training", "validation", "final_test")):
        for category, split_examples in _EXAMPLES.items():
            examples = split_examples[split_index]
            for example_index, text in enumerate(examples, start=1):
                sequence += 1
                classification.append(
                    _write_classification_fixture(
                        output_dir,
                        split,
                        sequence,
                        text,
                        "classified",
                        category,
                    )
                )
        for ambiguous_index in range(2):
            sequence += 1
            classification.append(
                _write_classification_fixture(
                    output_dir,
                    split,
                    sequence,
                    _AMBIGUOUS_EXAMPLES_BY_SPLIT[split][ambiguous_index],
                    "ambiguous",
                    None,
                    ambiguity_type=(
                        "conflicting" if split == "validation" else None
                    ),
                )
            )

    for ambiguity_type, text in _VALIDATION_AMBIGUOUS_EXAMPLES:
        sequence += 1
        classification.append(
            _write_classification_fixture(
                output_dir,
                "validation",
                sequence,
                text,
                "ambiguous",
                None,
                ambiguity_type=ambiguity_type,
            )
        )

    pdf_fixtures = _write_pdf_fixtures(output_dir)
    manifest = {
        "classification": classification,
        "pdf_fixtures": pdf_fixtures,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    return manifest


def _write_classification_fixture(
    output_dir, split, sequence, text, status, category, ambiguity_type=None
):
    file_name = "document-{0:03d}.txt".format(sequence)
    relative_path = "classification/{0}/{1}".format(split, file_name)
    path = output_dir / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n")

    record = {
        "fixture_id": "fixture-{0}-{1:03d}".format(split, sequence),
        "split": split,
        "status": status,
        "category": category,
        "project_id": "project-{0}-{1:03d}".format(split, sequence),
        "document_family": "family-{0}-{1:03d}".format(split, sequence),
        "template_id": "template-{0}-{1:03d}".format(split, sequence),
        "document_id": "document-{0:03d}".format(sequence),
        "tenant_id": "tenant-{0}".format(split),
        "file_name": file_name,
        "path": relative_path,
        "mime_type": "text/plain",
    }
    if ambiguity_type is not None:
        record["ambiguity_type"] = ambiguity_type
    return record


def _write_pdf_fixtures(output_dir):
    pdf_dir = output_dir / "pdf"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for scenario, text in _PDF_TEXT.items():
        file_name = "{0}.pdf".format(scenario)
        path = pdf_dir / file_name
        _write_text_pdf(path, text)
        records.append(
            {
                "scenario": scenario,
                "path": "pdf/{0}".format(file_name),
                "mime_type": "application/pdf",
                "expected_extraction": text,
            }
        )

    empty_path = pdf_dir / "empty.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with empty_path.open("wb") as file:
        writer.write(file)
    records.append(
        {
            "scenario": "empty",
            "path": "pdf/empty.pdf",
            "mime_type": "application/pdf",
            "expected_error_code": "PDF_NO_TEXT",
        }
    )

    corrupt_path = pdf_dir / "corrupt.pdf"
    corrupt_path.write_bytes(b"not a PDF document")
    records.append(
        {
            "scenario": "corrupt",
            "path": "pdf/corrupt.pdf",
            "mime_type": "application/pdf",
            "expected_error_code": "PDF_UNREADABLE",
        }
    )
    return records


def _write_text_pdf(path, text):
    document = canvas.Canvas(str(path), invariant=1)
    document.drawString(72, 720, text)
    document.save()
