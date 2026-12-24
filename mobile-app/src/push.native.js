import * as Notifications from 'expo-notifications';
import * as Device from 'expo-device';
import Constants from 'expo-constants';
import {Platform} from 'react-native';
Notifications.setNotificationHandler({handleNotification:async()=>({shouldShowBanner:true,shouldShowList:true,shouldPlaySound:false,shouldSetBadge:false})});
export async function registerPush(){
 if(!Device.isDevice)throw Error('Use um dispositivo físico com build de desenvolvimento.');
 const projectId=process.env.EXPO_PUBLIC_EAS_PROJECT_ID||Constants.easConfig?.projectId||Constants.expoConfig?.extra?.eas?.projectId;
 if(!projectId)throw Error('Projecto EAS ainda não configurado.');
 if(Platform.OS==='android')await Notifications.setNotificationChannelAsync('default',{name:'Kazy',importance:Notifications.AndroidImportance.DEFAULT});
 let permissions=await Notifications.getPermissionsAsync();
 if(!permissions.granted)permissions=await Notifications.requestPermissionsAsync();
 if(!permissions.granted)throw Error('Permissão de notificações recusada.');
 const token=(await Notifications.getExpoPushTokenAsync({projectId})).data;
 return {token,platform:Platform.OS};
}
export function listenPush(onOpen){
 const a=Notifications.addNotificationResponseReceivedListener(onOpen);
 return ()=>a.remove();
}
