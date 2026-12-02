<?php
// ESTRATTO P6 – aggiunta di un'allergia
// Origine: https://github.com/openemr/openemr/blob/v8_5_0/interface/patient_file/summary/stats_full.php
// Righe originali: 1-93, 218-293 (su 508)
// Permessi della pagina, apertura del modulo (dopclick) e pulsante Add della sezione Allergies. L'elenco delle allergie e la cancellazione sono omessi.
// Le parti omesse sono segnate con «…».


/**
 * stats_full.php
 *
 * @package   OpenEMR
 * @link      https://www.open-emr.org
 * @author    Rod Roark <rod@sunsetsystems.com>
 * @author    Brady Miller <brady.g.miller@gmail.com>
 * @author    Michael A. Smith <michael@opencoreemr.com>
 * @copyright Copyright (c) 2005-2017 Rod Roark <rod@sunsetsystems.com>
 * @copyright Copyright (c) 2018 Brady Miller <brady.g.miller@gmail.com>
 * @copyright Copyright (c) 2026 OpenCoreEMR Inc <https://opencoreemr.com/>
 * @license   https://github.com/openemr/openemr/blob/master/LICENSE GNU General Public License 3
 */

require_once('../../globals.php');
$srcdir = \OpenEMR\Core\OEGlobalsBag::getInstance()->getSrcDir();
$webserver_root = \OpenEMR\Core\OEGlobalsBag::getInstance()->getProjectDir();
require_once($webserver_root . '/custom/code_types.inc.php');
require_once($srcdir . '/options.inc.php');

use OpenEMR\Common\Acl\AccessDeniedHelper;
use OpenEMR\Common\Acl\AclMain;
use OpenEMR\Common\Csrf\CsrfUtils;
use OpenEMR\Common\Database\QueryUtils;
use OpenEMR\Common\Lists\IssueTypeRegistry;
use OpenEMR\Common\Session\SessionWrapperFactory;
use OpenEMR\Core\Header;
use OpenEMR\Core\OEGlobalsBag;
use OpenEMR\Menu\PatientMenuRole;
use OpenEMR\OeUI\OemrUI;
use OpenEMR\Services\ListService;
use OpenEMR\Services\Utils\DateFormatterUtils;

$pid = SessionWrapperFactory::getInstance()->getActiveSession()->get('pid', 0);
$ISSUE_TYPES = IssueTypeRegistry::issueTypes();

// Check if user has permission for any issue type.
$auth = false;
foreach ($ISSUE_TYPES as $type => $dummy) {
    if (AclMain::aclCheckIssue($type)) {
        $auth = true;
        break;
    }
}

if ($auth) {
    $tmp = getPatientData($pid, "squad");
    if ($tmp['squad'] && ! AclMain::aclCheckCore('squads', $tmp['squad'])) {
        AccessDeniedHelper::deny('Not authorized for squad: ' . $tmp['squad']);
    }
} else {
    AccessDeniedHelper::denyWithTemplate("ACL check failed for issue types: Patient Issues", xl("Patient Issues"));
}

 // Collect parameter(s)
 $category = empty($_REQUEST['category']) ? '' : $_REQUEST['category'];

// Get patient's preferred language for the patient education URL.
$tmp = getPatientData($pid, 'language');
$language = $tmp['language'];

$session = SessionWrapperFactory::getInstance()->getActiveSession();
?>
<html>
<head>
<?php Header::setupHeader(); ?>
<title><?php echo xlt('Patient Issues'); ?></title>
<script>

// callback from add_edit_issue.php:
// The close logic in add_edit_issue not working so dialog will do refresh
function refreshIssue(issue, title) {
    top.restoreSession();
    window.location=window.location;
}

function dopclick(id, category) {
    top.restoreSession();
    category = (category == 0) ? '' : category;
    let dlg_url = 'add_edit_issue.php?issue=' + encodeURIComponent(id) + '&thistype=' + encodeURIComponent(category);
    // dlgopen will call top.restoreSession
    dlgopen(dlg_url, '_blank', 1280, 900, '', <?php echo xlj("Add/Edit Issue"); ?>, {
        allowDrag: false,
        allowResize: true,
        resolvePromiseOn: 'close',
    }).then(() => {
        top.restoreSession();
        location.reload();
    });
}

// … (righe 94-217 omesse)
        <div id='patient_stats'>
            <form method='post' action='stats_full.php' onsubmit='return top.restoreSession()'>
                <?php foreach ($ISSUE_TYPES as $t => $focustitles) : ?>
                    <?php
                    if (!AclMain::aclCheckIssue($t)) {
                        continue;
                    }

                    if ($category && ($t !== $category)) {
                        continue;
                    }

                    $btnDelete = AclMain::aclCheckCore('admin', 'super');
                    $canSelect = $btnDelete;
                    $btnAdd = false;
                    if (AclMain::aclCheckIssue($t, '', ['write', 'addonly'])) {
                        // Check if we should use eRx interface for allergies/medications.
                        // Only redirect to eRx.php if the user has an eRx role configured,
                        // otherwise allow them to add allergies via the normal interface.
                        $userHasErxRole = false;
                        if (in_array($t, ['allergy', 'medications']) && OEGlobalsBag::getInstance()->getBoolean('erx_enable')) {
                            $session = SessionWrapperFactory::getInstance()->getActiveSession();
                            $erxRoleRow = QueryUtils::fetchSingleValue(
                                "SELECT newcrop_user_role FROM users WHERE id = ?",
                                'newcrop_user_role',
                                [$session->get('authUserID')]
                            );
                            $userHasErxRole = $erxRoleRow !== null && $erxRoleRow !== '';
                        }

                        if ($userHasErxRole) {
                            $btnAdd = [
                                'href' => '../../eRx.php?page=medentry',
                                'onclick' => 'top.restoreSession()',
                            ];
                        } else {
                            $btnAdd = [
                                'href' => '#',
                                'onclick' => 'dopclick(0, ' . attr_js($t) . ')'
                            ];
                        }
                    }

                    $condition = (OEGlobalsBag::getInstance()->getBoolean('erx_enable') && OEGlobalsBag::getInstance()->getBoolean('erx_medication_display') && $t == 'medication') ? "AND erx_uploaded != '1'" :  '';
                    $pres = sqlStatement("SELECT * FROM lists WHERE pid = ? AND type = ? $condition ORDER BY begdate", [$pid, $t]);
                    $noIssues = false;
                    $nothingRecorded = false;

                    // if no issues (will place a 'None' text vs. toggle algorithm here)
                    if (sqlNumRows($pres) < 1) {
                        if (getListTouch($pid, $t)) {
                            // Data entry has happened to this type, so can display an explicit None.
                            $noIssues = true;
                        } else {
                            // Data entry has not happened to this type, so can show the none selection option.
                            $nothingRecorded = true;
                        }
                    }

                    ?>
                    <div class="bg-light w-100 p-3 d-flex sticky-top justify-content-between align-items-center">
                        <div class="d-flex align-items-center">
                            <?php if (!($noIssues || $nothingRecorded)) : ?>
                                <input type="checkbox" class="selection-check mr-1" onclick="headerSelectionChanged(this, <?php echo attr_js($t);?>);" />
                                <button type="button" class="btn btn-text px-2" data-issue-type="<?php echo attr($t); ?>" data-action="toggle" data-expanded="false" aria-label="<?php echo xla("Expand or collapse all items in section"); ?>"><span class="fa fa-fw fa-expand" aria-hidden="true"></span></button>
                            <?php endif; ?>
                            <h4 class="d-inline-block p-0 m-0"><?php echo text($focustitles[0]); ?></h4>
                        </div>

                        <div class="btn-group" role="group">

                            <?php if ($btnAdd) : ?>
                            <a href="<?php echo attr($btnAdd['href']); ?>" class="btn btn-sm btn-text" onclick='<?php echo $btnAdd['onclick']; ?>'><span class="fa fa-fw fa-plus"></span>&nbsp;<?php echo xlt('Add'); ?></a>
                            <?php endif; ?>

                            <?php if ($btnDelete) : ?>
// … (righe 294-508 omesse)
