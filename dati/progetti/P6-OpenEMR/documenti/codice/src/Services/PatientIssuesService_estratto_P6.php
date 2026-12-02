<?php
// ESTRATTO P6 – aggiunta di un'allergia
// Origine: https://github.com/openemr/openemr/blob/v8_5_0/src/Services/PatientIssuesService.php
// Righe originali: 1-38, 60-87, 162-168, 351-351 (su 351)
// Costruttore, createIssue e validateIssueType. Ricerca, modifica e collegamento alle visite omessi.
// Le parti omesse sono segnate con «…».


/**
 * PatientIssuesService.php
 * @package openemr
 * @link      https://www.open-emr.org
 * @author    Stephen Nielson <stephen@nielson.org>
 * @copyright Copyright (c) 2021 Stephen Nielson <stephen@nielson.org>
 * @license   https://github.com/openemr/openemr/blob/master/LICENSE GNU General Public License 3
 */

namespace OpenEMR\Services;

use OpenEMR\Common\Database\QueryUtils;
use OpenEMR\Common\Session\SessionWrapperFactory;
use OpenEMR\Common\Uuid\UuidRegistry;
use OpenEMR\Events\Services\ServiceSaveEvent;
use OpenEMR\Services\Search\CompositeSearchField;
use OpenEMR\Services\Search\DateSearchField;
use OpenEMR\Services\Search\FhirSearchWhereClauseBuilder;
use OpenEMR\Services\Search\SearchModifier;
use OpenEMR\Services\Search\TokenSearchField;
use OpenEMR\Services\Search\TokenSearchValue;
use OpenEMR\Services\Traits\ServiceEventTrait;
use OpenEMR\Validators\ProcessingResult;

class PatientIssuesService extends BaseService
{
    use ServiceEventTrait;

    const ISSUES_TABLE_NAME = "lists";

    public function __construct()
    {
        parent::__construct(self::ISSUES_TABLE_NAME);
        UuidRegistry::createMissingUuidsForTables([self::ISSUES_TABLE_NAME]);
    }

// … (righe 39-59 omesse)
    public function createIssue($issueRecord)
    {
        $this->validateIssueType($issueRecord['type']);

        if (empty($issueRecord['pid'])) {
            throw new \InvalidArgumentException("issue pid cannot be empty for create");
        }
        if (!empty($issueRecord['id'])) {
            throw new \InvalidArgumentException("Cannot insert record with existing id");
        }

        $whiteListDict = $this->filterData($issueRecord);
        $whiteListDict = $this->dispatchSaveEvent(ServiceSaveEvent::EVENT_PRE_SAVE, $whiteListDict);
        $insert = $this->buildInsertColumns($whiteListDict, ['null_value' => null]);

        $sql = "INSERT INTO lists SET " . $insert['set'];
        $whiteListDict['id'] = QueryUtils::sqlInsert($sql, $insert['bind']);
        if ($issueRecord['type'] == "medication" && !empty($issueRecord['medication'])) {
            $medication = $issueRecord['medication'] ?? [];
            $medication['list_id'] = $whiteListDict['id'];
            $medicationIssueService = new MedicationPatientIssueService();
            $medication['id'] = $medicationIssueService->createIssue($medication);
            $whiteListDict['medication'] = $medication;
            $whiteListDict = $this->dispatchSaveEvent(ServiceSaveEvent::EVENT_POST_SAVE, $whiteListDict);
        }

        return $whiteListDict;
    }
// … (righe 88-161 omesse)
    private function validateIssueType($type)
    {
        $value = QueryUtils::fetchSingleValue("select type FROM issue_types WHERE type = ? ", 'type', $type);
        if (empty($value)) {
            throw new \InvalidArgumentException("Invalid issue type sent");
        }
    }
// … (righe 169-350 omesse)
}
