<?php
// ESTRATTO P6 – aggiunta di un'allergia
// Origine: https://github.com/openemr/openemr/blob/v8_5_0/apis/routes/_rest_routes_standard.inc.php
// Righe originali: 1-23, 28-28, 50-50, 278-284, 722-722 (su 722)
// Solo la rotta POST /api/patient/:puuid/allergy.
// Le parti omesse sono segnate con «…».


/**
 * Standard API Routes
 *
 * @package   OpenEMR
 * @link      https://www.open-emr.org
 * @author    Matthew Vita <matthewvita48@gmail.com>
 * @author    Jerry Padgett <sjpadgett@gmail.com>
 * @author    Brady Miller <brady.g.miller@gmail.com>
 * @author    Yash Raj Bothra <yashrajbothra786@gmail.com>
 * @author    Stephen Nielson <snielson@discoverandchange.com>
 * @copyright Copyright (c) 2018 Matthew Vita <matthewvita48@gmail.com>
 * @copyright Copyright (c) 2018-2020 Jerry Padgett <sjpadgett@gmail.com>
 * @copyright Copyright (c) 2019-2021 Brady Miller <brady.g.miller@gmail.com>
 * @copyright Copyright (c) 2020 Yash Raj Bothra <yashrajbothra786@gmail.com>
 * @copyright Copyright (c) 2024 Care Management Solutions, Inc. <stephen.waite@cmsvt.com>
 * @license   https://github.com/openemr/openemr/blob/master/LICENSE GNU General Public License 3
 */

use OpenEMR\Common\Http\HttpRestRequest;
use OpenEMR\Common\Uuid\UuidRegistry;
use OpenEMR\RestControllers\AllergyIntoleranceRestController;
// … (righe 24-27 omesse)
use OpenEMR\RestControllers\Config\RestConfig;
// … (righe 29-49 omesse)
return [
// … (righe 51-277 omesse)
    "POST /api/patient/:puuid/allergy" => function ($puuid, HttpRestRequest $request) {
        RestConfig::request_authorization_check($request, "patients", "med");
        $data = (array) (json_decode(file_get_contents("php://input")));
        $return = (new AllergyIntoleranceRestController())->post($puuid, $data);

        return $return;
    },
// … (righe 285-721 omesse)
];
