<?php
// ESTRATTO P6 – aggiunta di un'allergia
// Origine: https://github.com/openemr/openemr/blob/v8_5_0/src/RestControllers/AllergyIntoleranceRestController.php
// Righe originali: 1-52, 197-230, 328-328 (su 328)
// Schema della richiesta, campi ammessi, costruttore e post. Lettura, modifica ed eliminazione omesse.
// Le parti omesse sono segnate con «…».


/**
 * AllergyIntoleranceRestController
 *
 * @package   OpenEMR
 * @link      https://www.open-emr.org
 * @author    Yash Bothra <yashrajbothra786@gmail.com>
 * @copyright Copyright (c) 2020 Yash Bothra <yashrajbothra786@gmail.com>
 * @license   https://github.com/openemr/openemr/blob/master/LICENSE GNU General Public License 3
 */

namespace OpenEMR\RestControllers;

use OpenApi\Attributes as OA;
use OpenEMR\Common\Uuid\UuidRegistry;
use OpenEMR\RestControllers\RestControllerHelper;
use OpenEMR\Services\AllergyIntoleranceService;
use OpenEMR\Services\PatientService;
use OpenEMR\Validators\ProcessingResult;

#[OA\Schema(
    schema: 'api_allergy_request',
    description: 'Schema for the allergy request',
    required: ['title', 'begdate'],
    properties: [
        new OA\Property(property: 'title', description: 'The title of allergy.', type: 'string'),
        new OA\Property(property: 'begdate', description: 'The beginning date of allergy.', type: 'string'),
        new OA\Property(property: 'enddate', description: 'The end date of allergy.', type: 'string'),
        new OA\Property(property: 'diagnosis', description: 'The diagnosis of allergy. In format `<codetype>:<code>`', type: 'string'),
    ],
    example: ['title' => 'Iodine', 'begdate' => '2010-10-13', 'enddate' => null]
)]
class AllergyIntoleranceRestController
{
    private $allergyIntoleranceService;

    /**
     * White list of search/insert fields
     */
    private const WHITELISTED_FIELDS = [
        'title',
        'begdate',
        'enddate',
        'diagnosis',
        'comments'
    ];

    public function __construct()
    {
        $this->allergyIntoleranceService = new AllergyIntoleranceService();
    }
// … (righe 53-196 omesse)
    #[OA\Post(
        path: '/api/patient/{puuid}/allergy',
        description: 'Submits a new allergy',
        tags: ['standard'],
        parameters: [
            new OA\Parameter(
                name: 'puuid',
                in: 'path',
                description: 'The uuid for the patient.',
                required: true,
                schema: new OA\Schema(type: 'string')
            ),
        ],
        requestBody: new OA\RequestBody(
            required: true,
            content: new OA\MediaType(
                mediaType: 'application/json',
                schema: new OA\Schema(ref: '#/components/schemas/api_allergy_request')
            )
        ),
        responses: [
            new OA\Response(response: '200', ref: '#/components/responses/standard'),
            new OA\Response(response: '400', ref: '#/components/responses/badrequest'),
            new OA\Response(response: '401', ref: '#/components/responses/unauthorized'),
        ],
        security: [['openemr_auth' => []]]
    )]
    public function post($puuid, $data)
    {
        $filteredData = $this->allergyIntoleranceService->filterData($data, self::WHITELISTED_FIELDS);
        $filteredData['puuid'] = $puuid;
        $processingResult = $this->allergyIntoleranceService->insert($filteredData);
        return RestControllerHelper::handleProcessingResult($processingResult, 201);
    }
// … (righe 231-327 omesse)
}
